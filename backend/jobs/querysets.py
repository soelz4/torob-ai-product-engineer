from django.db.models import Exists, OuterRef, Prefetch, Q
from django.utils import timezone

from .models import Job, Listing


def active_listing_queryset():
    return Listing.objects.filter(is_active=True).filter(
        Q(valid_through__isnull=True) | Q(valid_through__gt=timezone.now())
    )


def active_jobs():
    return Job.objects.filter(Exists(active_listing_queryset().filter(job_id=OuterRef("pk"))))


def with_job_details(queryset):
    return queryset.select_related("company").prefetch_related(
        Prefetch(
            "listings",
            queryset=active_listing_queryset().select_related("source").order_by("source__name"),
            to_attr="active_listings",
        )
    )
