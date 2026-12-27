from django.db import transaction
from django.utils import timezone

from .models import Company, Job, Listing, Source
from .normalization import fingerprint, normalize


@transaction.atomic
def upsert_listing(source, posting):
    company_key = normalize(posting["company"])[:250]
    if source.adapter == Source.Adapter.DEMO:
        company_key = f"demo:{company_key}"
    company, _ = Company.objects.get_or_create(
        normalized_name=company_key,
        defaults={
            "name": posting["company"],
            "website": posting.get("company_website", ""),
            "description": posting.get("company_description", ""),
        },
    )
    if posting.get("company_website") and not company.website:
        Company.objects.filter(pk=company.pk, website="").update(website=posting["company_website"])
    key = fingerprint(
        company.normalized_name, posting["title"], posting["location"], posting["employment_type"]
    )
    values = {
        field: posting[field]
        for field in (
            "title",
            "description",
            "location",
            "category",
            "employment_type",
            "experience",
            "workplace",
            "salary_min",
            "salary_max",
            "published_at",
        )
    }
    values["company"] = company
    job, _ = Job.objects.get_or_create(fingerprint=key, defaults=values)
    job = Job.objects.select_for_update().get(pk=job.pk)
    before = {field: getattr(job, field) for field in values}
    before["search_text"] = job.search_text
    # Keep known data when another source omits an attribute, and prefer the newest publication date.
    for field, value in values.items():
        if field == "published_at":
            if value and (job.published_at is None or value > job.published_at):
                job.published_at = value
        elif value not in (None, "", "unknown"):
            setattr(job, field, value)
    if job.salary_min and job.salary_max and job.salary_min > job.salary_max:
        job.salary_min, job.salary_max = posting["salary_min"], posting["salary_max"]
    job.search_text = normalize(
        f"{job.title} {company.name} {job.location} {job.category} {job.description}"
    )
    changed = [field for field, value in before.items() if getattr(job, field) != value]
    if changed:
        job.save(update_fields=[*changed, "updated_at"])
    now = timezone.now()
    deadline = posting.get("valid_through")
    listing, _ = Listing.objects.update_or_create(
        source=source,
        external_id=posting["external_id"],
        defaults={
            "job": job,
            "url": posting.get("url", ""),
            "published_at": posting["published_at"],
            "valid_through": deadline,
            "last_seen_at": now,
            "is_active": not deadline or deadline > now,
        },
    )
    return listing
