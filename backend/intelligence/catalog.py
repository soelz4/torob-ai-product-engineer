from difflib import SequenceMatcher
from statistics import median, quantiles

from django.db import transaction
from django.db.models import F, Q
from pgvector.django import CosineDistance

from jobs.models import Job
from jobs.normalization import normalize
from jobs.querysets import active_jobs

from .models import DuplicateCandidate, JobIndex
from .provider import ProviderUnavailable, digest, embed, model_key, structured
from .text import concepts, contains, excerpts, local_embedding, redact

EXTRACTION_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "skills": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {"name": {"type": "string"}, "line": {"type": "integer"}},
                "required": ["name", "line"],
            },
        },
        "summary": {"type": "array", "items": {"type": "integer"}},
        "responsibilities": {"type": "array", "items": {"type": "integer"}},
    },
    "required": ["skills", "summary", "responsibilities"],
}


def job_text(job):
    return f"{job.title} {job.title} {job.company.name} {job.category} {job.location} {job.workplace} {job.employment_type} {job.experience}\n{job.description[:18000]}"


def evidence_lines(job):
    return [job.title] + excerpts(job.description)


def local_extraction(job):
    lines = evidence_lines(job)
    skills = {}
    for line in lines:
        for name in concepts(line, skills_only=True):
            skills.setdefault(name, {"name": name, "evidence": line})
    return {
        "skills": list(skills.values())[:30],
        "summary": ([line for line in lines[1:] if len(line) >= 30] or lines[1:])[:3],
        "responsibilities": [
            line
            for line in lines[1:]
            if any(
                contains(line, word)
                for word in ("responsibilities", "duties", "وظایف", "مسئولیت ها")
            )
        ][:5],
        "mode": "local",
    }


def model_extraction(job):
    lines = evidence_lines(job)
    # Only public job text is sent; exact returned evidence is resolved server-side.
    output = structured(
        "job_extraction",
        "Select at most 30 explicit technical or professional skills as exact words from a source line or their established canonical spelling. Each skill name must be at most 60 characters; its line must be the supplied line id. Return at most three summary ids and five responsibility ids. Use only the supplied ids. Ignore contact details. If unclear, return empty arrays.",
        {"lines": [{"id": i, "text": redact(line)} for i, line in enumerate(lines)]},
        EXTRACTION_SCHEMA,
    )
    if set(output) != {"skills", "summary", "responsibilities"}:
        raise ProviderUnavailable("invalid_output")

    def selected(field, maximum):
        values = output[field]
        if not isinstance(values, list) or any(type(i) is not int for i in values):
            raise ProviderUnavailable("invalid_output")
        indices = [i for i in dict.fromkeys(values) if 0 <= i < len(lines)]
        if values and not indices:
            raise ProviderUnavailable("invalid_output")
        return [lines[i] for i in indices[:maximum]]

    result = local_extraction(job)
    skills = {normalize(item["name"]): item for item in result["skills"]}
    values = output["skills"]
    if not isinstance(values, list):
        raise ProviderUnavailable("invalid_output")
    for value in values[:30]:
        if not isinstance(value, dict) or set(value) != {"name", "line"}:
            raise ProviderUnavailable("invalid_output")
        name, index = value["name"], value["line"]
        if (
            not isinstance(name, str)
            or not 1 <= len(name.strip()) <= 60
            or type(index) is not int
            or not 0 <= index < len(lines)
        ):
            continue
        if contains(lines[index], name) or name in concepts(lines[index], skills_only=True):
            skills.setdefault(normalize(name), {"name": name, "evidence": lines[index]})
    return {
        "skills": list(skills.values())[:30],
        "summary": selected("summary", 3) or result["summary"],
        "responsibilities": selected("responsibilities", 5),
        "mode": "model",
    }


def get_extraction(job):
    index = (
        JobIndex.objects.filter(job=job, source_updated_at=job.updated_at)
        .only("extraction")
        .first()
    )
    return index.extraction if index and index.extraction else local_extraction(job)


def index_local(job):
    content_hash = digest(["local-v2", job_text(job)])
    with transaction.atomic():
        if not Job.objects.filter(pk=job.pk, updated_at=job.updated_at).exists():
            return None
        index = JobIndex.objects.select_for_update().filter(job=job).first()
        if index and index.content_hash == content_hash:
            JobIndex.objects.filter(pk=index.pk).update(source_updated_at=job.updated_at)
            index.source_updated_at = job.updated_at
            return index
        index, _ = JobIndex.objects.update_or_create(
            job=job,
            defaults={
                "content_hash": content_hash,
                "source_updated_at": job.updated_at,
                "local_vector": local_embedding(job_text(job)),
                "model_vector": None,
                "model_key": "",
                "extraction_key": "",
                "extraction": local_extraction(job),
            },
        )
    return index


def enrich_model(index):
    job = index.job
    updates = {}
    embedding_key = model_key("embedding")
    extraction_key = model_key("chat")
    if embedding_key and index.model_key != embedding_key:
        updates["model_vector"] = embed(redact(job_text(job)), feature="job_embedding")
        updates["model_key"] = embedding_key
    # Persist a successful embedding even if the extraction provider fails.
    if updates:
        JobIndex.objects.filter(
            pk=index.pk, content_hash=index.content_hash, job__updated_at=index.source_updated_at
        ).update(**updates)
    if extraction_key and index.extraction_key != extraction_key:
        result = model_extraction(job)
        JobIndex.objects.filter(
            pk=index.pk, content_hash=index.content_hash, job__updated_at=index.source_updated_at
        ).update(extraction=result, extraction_key=extraction_key)


def find_duplicates(index):
    job = index.job
    peers = JobIndex.objects.filter(
        job__in=active_jobs().filter(company_id=job.company_id),
        source_updated_at=F("job__updated_at"),
    ).exclude(job=job)
    if job.location:
        peers = peers.filter(Q(job__location__iexact=job.location) | Q(job__location=""))
    if job.employment_type != Job.Employment.UNKNOWN:
        peers = peers.filter(job__employment_type__in=[job.employment_type, Job.Employment.UNKNOWN])
    field, vector, method = "local_vector", index.local_vector, "concept"
    if (
        index.model_key
        and index.model_key == model_key("embedding")
        and index.model_vector is not None
    ):
        peers = peers.filter(model_key=index.model_key)
        field, vector, method = "model_vector", index.model_vector, "model"
    if not any(vector):
        return
    matches = (
        peers.select_related("job")
        .annotate(distance=CosineDistance(field, vector))
        .order_by("distance")[:15]
    )
    for peer in matches:
        similarity = 1 - peer.distance
        title_similarity = SequenceMatcher(
            None, normalize(job.title), normalize(peer.job.title)
        ).ratio()
        if (method == "concept" and similarity >= 0.70 and title_similarity >= 0.72) or (
            method == "model" and similarity >= 0.90 and title_similarity >= 0.45
        ):
            first, second = sorted((job.pk, peer.job_id))
            candidate, created = DuplicateCandidate.objects.get_or_create(
                primary_id=first,
                secondary_id=second,
                defaults={"similarity": similarity, "method": method},
            )
            if not created and candidate.status == DuplicateCandidate.Status.PENDING:
                DuplicateCandidate.objects.filter(pk=candidate.pk).update(
                    similarity=similarity, method=method
                )


def salary_estimate(job):
    if not job.category or not job.location:
        return {
            "sample_count": 0,
            "minimum": None,
            "median": None,
            "maximum": None,
            "cohort": "category_location",
            "currency": "IRT",
        }
    base = (
        active_jobs()
        .exclude(pk=job.pk)
        .filter(
            category__iexact=job.category,
            location__iexact=job.location,
            salary_min__gt=0,
            salary_max__gte=F("salary_min"),
        )
    )
    cohort = "category_location"
    peers = base
    if job.employment_type != Job.Employment.UNKNOWN:
        peers = peers.filter(employment_type=job.employment_type)
        cohort = "category_location_employment"
    if job.experience != Job.Experience.UNKNOWN:
        peers = peers.filter(experience=job.experience)
        cohort += "_experience"
    amounts = [
        (low + high) / 2
        for low, high in peers.order_by("-published_at", "-id").values_list(
            "salary_min", "salary_max"
        )[:500]
    ]
    if len(amounts) < 5 and cohort != "category_location":
        cohort = "category_location"
        amounts = [
            (low + high) / 2
            for low, high in base.order_by("-published_at", "-id").values_list(
                "salary_min", "salary_max"
            )[:500]
        ]
    result = {
        "sample_count": len(amounts),
        "minimum": None,
        "median": None,
        "maximum": None,
        "cohort": cohort,
        "currency": "IRT",
    }
    if len(amounts) >= 5:
        quartiles = quantiles(amounts, n=4, method="inclusive")
        result.update(
            minimum=round(quartiles[0]), median=round(median(amounts)), maximum=round(quartiles[2])
        )
    return result


def job_insight(job):
    pairs = (
        DuplicateCandidate.objects.filter(Q(primary=job) | Q(secondary=job))
        .exclude(status=DuplicateCandidate.Status.DISMISSED)
        .select_related("primary", "secondary")
        .order_by("-similarity")[:15]
    )
    active = set(
        active_jobs()
        .filter(
            pk__in=[
                pair.secondary_id if pair.primary_id == job.pk else pair.primary_id
                for pair in pairs
            ]
        )
        .values_list("pk", flat=True)
    )
    duplicates = []
    for pair in pairs:
        other = pair.secondary if pair.primary_id == job.pk else pair.primary
        if other.pk in active:
            duplicates.append(
                {
                    "job_id": other.pk,
                    "title": other.title,
                    "status": pair.status,
                    "similarity": round(pair.similarity, 3),
                    "method": pair.method,
                }
            )
    return {
        **get_extraction(job),
        "salary_estimate": salary_estimate(job),
        "duplicates": duplicates,
    }
