from functools import reduce
from operator import add, or_

from django.contrib.postgres.search import SearchQuery, SearchVector
from django.db.models import Case, F, IntegerField, Q, Value, When
from django.db.models.functions import Cast

from jobs.normalization import normalize
from jobs.querysets import active_jobs, with_job_details


def recommended_jobs(profile):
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
    queryset = queryset.filter(reduce(or_, (condition for condition, _ in conditions.values())))
    scores = {
        f"match_{name}": Case(
            When(condition, then=Value(weight)), default=Value(0), output_field=IntegerField()
        )
        for name, (condition, weight) in conditions.items()
    }
    maximum = sum(weight for _, weight in conditions.values())
    total = reduce(add, (F(field) for field in scores))
    return with_job_details(
        queryset.annotate(**scores)
        .annotate(match_score=Cast(total * 100 / maximum, IntegerField()))
        .order_by("-match_score", F("published_at").desc(nulls_last=True), "-id")
    )
