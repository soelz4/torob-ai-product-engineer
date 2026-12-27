from datetime import timedelta
from itertools import batched

from django.db import transaction
from django.db.models import Exists, OuterRef
from django.utils import timezone

from jobs.filters import JobFilter
from jobs.querysets import active_jobs

from .models import Application, CareerAlert, SavedSearch


@transaction.atomic
def scan_saved_search(search_id):
    search = (
        SavedSearch.objects.select_for_update().filter(pk=search_id, alerts_enabled=True).first()
    )
    if search is None:
        return
    now = timezone.now()
    # Revisit a short overlap to account for listings committed during a previous scan.
    since = search.alerts_since
    if search.last_checked_at:
        since = max(since, search.last_checked_at - timedelta(hours=1))
    jobs = active_jobs().filter(created_at__gt=since, created_at__lte=now)
    filters = JobFilter(search.filters, queryset=jobs)
    if not filters.is_valid():
        raise ValueError(f"Invalid filters on saved search {search.pk}")
    matches = (
        filters.qs.exclude(
            Exists(CareerAlert.objects.filter(saved_search=search, job_id=OuterRef("pk")))
        )
        .order_by("created_at", "pk")
        .values_list("pk", "title", "company__name")
    )
    for batch in batched(matches.iterator(chunk_size=200), 200):
        CareerAlert.objects.bulk_create(
            [
                CareerAlert(
                    user_id=search.user_id,
                    kind=CareerAlert.Kind.JOB_MATCH,
                    saved_search=search,
                    job_id=job_id,
                    title=title,
                    company_name=company,
                    search_name=search.name,
                    dedupe_key=f"search:{search.pk}:{job_id}",
                )
                for job_id, title, company in batch
            ],
            ignore_conflicts=True,
        )
    search.last_checked_at = now
    search.save(update_fields=["last_checked_at"])


def scan_application_reminders():
    today = timezone.localdate()
    active = Application.objects.filter(
        status__in=[
            Application.Status.INTERESTED,
            Application.Status.APPLIED,
            Application.Status.INTERVIEW,
            Application.Status.OFFER,
        ]
    )
    for kind, field, applications in (
        (CareerAlert.Kind.FOLLOW_UP, "follow_up_on", active),
        (
            CareerAlert.Kind.OFFER_DEADLINE,
            "offer_deadline",
            active.filter(status=Application.Status.OFFER),
        ),
    ):
        due = (
            applications.filter(**{f"{field}__lte": today})
            .exclude(
                Exists(
                    CareerAlert.objects.filter(
                        application_id=OuterRef("pk"), kind=kind, due_on=OuterRef(field)
                    )
                )
            )
            .order_by("pk")
        )
        for batch in batched(
            due.values_list("pk", "user_id", "title", "company_name", field).iterator(
                chunk_size=200
            ),
            200,
        ):
            CareerAlert.objects.bulk_create(
                [
                    CareerAlert(
                        user_id=user_id,
                        application_id=pk,
                        kind=kind,
                        title=title,
                        company_name=company,
                        due_on=date,
                        dedupe_key=f"{kind}:{pk}:{date}",
                    )
                    for pk, user_id, title, company, date in batch
                ],
                ignore_conflicts=True,
            )
