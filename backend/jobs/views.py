from django.db import DatabaseError, connection
from django.db.models import Count, Q
from django.http import JsonResponse
from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from intelligence.models import DuplicateCandidate
from intelligence.search import group_confirmed_duplicates

from .filters import JobFilter
from .models import Company, Job, Source
from .querysets import active_jobs, active_listing_queryset, with_job_details
from .serializers import CompanySerializer, JobSerializer


class JobViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = JobSerializer
    filterset_class = JobFilter
    queryset = Job.objects.none()

    def get_queryset(self):
        return with_job_details(active_jobs())

    def get_throttles(self):
        if self.request.query_params.get("mode") in ("semantic", "hybrid"):
            self.throttle_scope = "ai_search"
            return [ScopedRateThrottle()]
        return super().get_throttles()

    def filter_queryset(self, queryset):
        queryset = super().filter_queryset(queryset)
        if (
            self.action == "list"
            and not self.request.query_params.get("ids")
            and DuplicateCandidate.objects.filter(
                status=DuplicateCandidate.Status.CONFIRMED
            ).exists()
        ):
            return group_confirmed_duplicates(queryset)
        return queryset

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
