from datetime import timedelta

import django_filters
from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.db import DatabaseError, connection
from django.db.models import Count, Exists, F, OuterRef, Prefetch, Q
from django.http import JsonResponse
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Company, Job, Listing, Source
from .normalization import normalize
from .serializers import CompanySerializer, JobSerializer


def active_listing_queryset():
    return Listing.objects.filter(is_active=True).filter(
        Q(valid_through__isnull=True) | Q(valid_through__gt=timezone.now())
    )


def active_jobs():
    return Job.objects.filter(Exists(active_listing_queryset().filter(job_id=OuterRef("pk"))))


class JobFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(method="search")
    location = django_filters.CharFilter(field_name="location", lookup_expr="iexact")
    category = django_filters.CharFilter(field_name="category", lookup_expr="iexact")
    company = django_filters.NumberFilter(field_name="company_id")
    salary_min = django_filters.NumberFilter(method="minimum_salary", min_value=0)
    salary_max = django_filters.NumberFilter(method="maximum_salary", min_value=0)
    days = django_filters.ChoiceFilter(
        choices=[
            ("1", "1 day"),
            ("3", "3 days"),
            ("7", "7 days"),
            ("14", "14 days"),
            ("30", "30 days"),
        ],
        method="published_since",
    )
    source = django_filters.CharFilter(method="source_filter")
    ids = django_filters.CharFilter(method="filter_ids", max_length=1000)
    ordering = django_filters.ChoiceFilter(
        choices=[("newest", "Newest"), ("salary", "Salary"), ("relevance", "Relevance")],
        method="order",
    )

    class Meta:
        model = Job
        fields = ("employment_type", "experience", "workplace")

    def search(self, queryset, name, value):
        value = normalize(value)[:255]
        if not value:
            return queryset
        vector = SearchVector("search_text", config="simple")
        query = SearchQuery(value, config="simple", search_type="plain")
        return (
            queryset.annotate(search=vector, rank=SearchRank(vector, query))
            .filter(search=query)
            .order_by("-rank", F("published_at").desc(nulls_last=True), "-id")
        )

    def minimum_salary(self, queryset, name, value):
        return queryset.filter(
            Q(salary_max__gte=value) | Q(salary_max__isnull=True, salary_min__gte=value)
        )

    def maximum_salary(self, queryset, name, value):
        return queryset.filter(
            Q(salary_min__lte=value) | Q(salary_min__isnull=True, salary_max__lte=value)
        )

    def published_since(self, queryset, name, value):
        return queryset.filter(published_at__gte=timezone.now() - timedelta(days=int(value)))

    def source_filter(self, queryset, name, value):
        return queryset.filter(
            Exists(active_listing_queryset().filter(job_id=OuterRef("pk"), source__slug=value))
        )

    def filter_ids(self, queryset, name, value):
        ids = value.split(",")
        if len(ids) > 50 or any(
            not item.isascii() or not item.isdigit() or len(item) > 18 for item in ids
        ):
            return queryset.none()
        return queryset.filter(pk__in=[int(item) for item in ids])

    def order(self, queryset, name, value):
        if value == "salary":
            return queryset.order_by(
                F("salary_max").desc(nulls_last=True), F("salary_min").desc(nulls_last=True), "-id"
            )
        if value == "relevance" and "rank" in queryset.query.annotations:
            return queryset.order_by("-rank", F("published_at").desc(nulls_last=True), "-id")
        return queryset.order_by(F("published_at").desc(nulls_last=True), "-id")


class JobViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = JobSerializer
    filterset_class = JobFilter
    queryset = Job.objects.none()

    def get_queryset(self):
        return (
            active_jobs()
            .select_related("company")
            .prefetch_related(
                Prefetch(
                    "listings",
                    queryset=active_listing_queryset()
                    .select_related("source")
                    .order_by("source__name"),
                    to_attr="active_listings",
                )
            )
        )

    @extend_schema(responses={200: {"type": "object", "additionalProperties": True}})
    @action(detail=False, methods=["get"], filter_backends=[], pagination_class=None)
    def facets(self, request):
        jobs = active_jobs()

        def options(field):
            return list(
                jobs.exclude(**{field: ""}).order_by(field).values_list(field, flat=True).distinct()
            )

        sources = (
            Source.objects.annotate(
                active_jobs=Count(
                    "listings__job",
                    filter=Q(listings__in=active_listing_queryset()),
                    distinct=True,
                )
            )
            .filter(Q(active_jobs__gt=0) | ~Q(adapter=Source.Adapter.DEMO))
            .order_by("name")
        )
        companies = list(
            jobs.order_by("company__name", "company_id")
            .values("company_id", "company__name")
            .distinct()
        )
        return Response(
            {
                "locations": options("location"),
                "categories": options("category"),
                "sources": [
                    {
                        "value": source.slug,
                        "label": source.name,
                        "enabled": source.enabled,
                        "active_jobs": source.active_jobs,
                    }
                    for source in sources
                ],
                "companies": [
                    {"value": row["company_id"], "label": row["company__name"]} for row in companies
                ],
                "total": jobs.count(),
            }
        )


class CompanyViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CompanySerializer
    queryset = Company.objects.annotate(
        active_jobs=Count("jobs", filter=Q(jobs__in=active_jobs()), distinct=True)
    ).order_by("name")


def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return JsonResponse({"status": "ok", "database": "ok"})
    except DatabaseError:
        return JsonResponse({"status": "unavailable", "database": "unavailable"}, status=503)
