from functools import reduce
from operator import add, or_

from django.contrib.postgres.search import SearchQuery, SearchVector
from django.db.models import Case, CharField, F, FloatField, IntegerField, Q, Value, When
from django.db.models.functions import Cast, Coalesce, Greatest
from pgvector.django import CosineDistance

from intelligence.text import local_embedding
from jobs.normalization import normalize
from jobs.querysets import active_jobs, with_job_details


def recommended_jobs(profile, smart=False, model_vector=None, embedding_key=""):
    conditions = {}
    queryset = active_jobs()
    role = normalize(profile.target_role or profile.headline)
    skills = [normalize(skill) for skill in profile.skills if normalize(skill)]
    if role or skills:
        queryset = queryset.annotate(search=SearchVector("search_text", config="simple"))
    if role:
        conditions["role"] = (Q(search=SearchQuery(role, config="simple")), 35)
    if skills:
        query = reduce(or_, (SearchQuery(skill, config="simple") for skill in skills))
        conditions["skills"] = (Q(search=query), 25)
    preferences = {
        "location": ("location__iexact", profile.preferred_location or profile.location, 15),
        "category": ("category__iexact", profile.category, 20),
        "experience": ("experience", profile.experience, 10),
        "workplace": ("workplace", profile.workplace, 10),
        "employment_type": ("employment_type", profile.employment_type, 10),
    }
    for name, (field, value, weight) in preferences.items():
        if value and value != "unknown":
            conditions[name] = (Q(**{field: value}), weight)
    if profile.salary_min:
        conditions["salary_min"] = (
            Q(salary_max__gte=profile.salary_min)
            | Q(salary_max__isnull=True, salary_min__gte=profile.salary_min),
            10,
        )
    if not conditions:
        return with_job_details(queryset.none())
    condition = reduce(or_, (condition for condition, _ in conditions.values()))
    vector = local_embedding(" ".join([role, *skills])) if smart and (role or skills) else []
    if any(vector):
        fresh = Q(intelligence__source_updated_at=F("updated_at"))
        local_score = Greatest(
            Value(0.0),
            Coalesce(Value(1.0) - CosineDistance("intelligence__local_vector", vector), Value(0.0)),
        )
        scores = [When(fresh, then=local_score)]
        model_condition = fresh & Q(
            intelligence__model_key=embedding_key, intelligence__model_vector__isnull=False
        )
        if model_vector is not None:
            scores.insert(
                0,
                When(
                    model_condition,
                    then=Greatest(
                        Value(0.0),
                        Value(1.0) - CosineDistance("intelligence__model_vector", model_vector),
                    ),
                ),
            )
            ranking_mode = Case(
                When(model_condition, then=Value("model")),
                default=Value("local"),
                output_field=CharField(),
            )
        else:
            ranking_mode = Value("local", output_field=CharField())
        queryset = queryset.annotate(
            semantic_score=Case(*scores, default=Value(0.0), output_field=FloatField()),
            ranking_mode=ranking_mode,
        )
        condition |= Q(ranking_mode="local", semantic_score__gte=0.12) | Q(
            ranking_mode="model", semantic_score__gte=0.45
        )
    queryset = queryset.filter(condition)
    scores = {
        f"match_{name}": Case(
            When(condition, then=Value(weight)), default=Value(0), output_field=IntegerField()
        )
        for name, (condition, weight) in conditions.items()
    }
    maximum = sum(weight for _, weight in conditions.values())
    total = reduce(add, (F(field) for field in scores))
    queryset = queryset.annotate(**scores).annotate(
        match_score=Cast(total * 100 / maximum, IntegerField())
    )
    if any(vector):
        queryset = queryset.annotate(
            ranking_score=F("match_score") * 0.75 + F("semantic_score") * 25
        )
        ordering = "-ranking_score"
    else:
        ordering = "-match_score"
    return with_job_details(
        queryset.order_by(ordering, F("published_at").desc(nulls_last=True), "-id")
    )
