import logging
from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from jobs.querysets import active_jobs

from .analysis import build_analysis
from .catalog import enrich_model, find_duplicates, index_local
from .models import AnalysisRun, JobIndex, ProviderUsage
from .provider import ProviderUnavailable, digest, model_key

logger = logging.getLogger(__name__)


@shared_task(soft_time_limit=120, time_limit=150)
def process_analysis(run_id):
    with transaction.atomic():
        run = (
            AnalysisRun.objects.select_for_update()
            .filter(pk=run_id, status=AnalysisRun.Status.PENDING)
            .first()
        )
        if not run:
            return
        run.status = AnalysisRun.Status.RUNNING
        run.save(update_fields=["status", "updated_at"])
    try:
        result = build_analysis(run)
        status = AnalysisRun.Status.COMPLETE
    except Exception as error:
        result = {}
        status = AnalysisRun.Status.FAILED
        logger.warning(
            "Career analysis failed",
            extra={"feature": run.feature, "error_type": type(error).__name__},
        )
    AnalysisRun.objects.filter(pk=run_id, status=AnalysisRun.Status.RUNNING).update(
        status=status, result=result, updated_at=timezone.now()
    )


@shared_task(soft_time_limit=240, time_limit=270)
def refresh_catalog():
    stale = (
        active_jobs()
        .filter(Q(intelligence__isnull=True) | ~Q(intelligence__source_updated_at=F("updated_at")))
        .select_related("company")
        .order_by("pk")[: settings.AI_INDEX_BATCH_SIZE]
    )
    for job in stale:
        try:
            index = index_local(job)
            if index:
                find_duplicates(index)
        except Exception as error:
            logger.warning(
                "Catalog indexing failed",
                extra={"job_id": job.pk, "error_type": type(error).__name__},
            )
    if model_key("embedding") or model_key("chat"):
        refresh_models.delay()


@shared_task(soft_time_limit=240, time_limit=270)
def refresh_models():
    embedding_key, extraction_key = model_key("embedding"), model_key("chat")
    if not (embedding_key or extraction_key):
        return
    if cache.get("ai:catalog-provider-cooldown"):
        return
    pending = Q(pk__in=[])
    if embedding_key:
        pending |= ~Q(model_key=embedding_key)
    if extraction_key:
        pending |= ~Q(extraction_key=extraction_key)
    indexes = (
        JobIndex.objects.filter(
            pending, source_updated_at=F("job__updated_at"), job__in=active_jobs()
        )
        .select_related("job__company")
        .order_by("pk")
    )
    attempted = 0
    for index in indexes.iterator(chunk_size=100):
        retry_key = "ai:catalog-retry:" + digest(
            [index.pk, index.content_hash, embedding_key, extraction_key]
        )
        if cache.get(retry_key):
            continue
        attempted += 1
        try:
            enrich_model(index)
            index.refresh_from_db()
            find_duplicates(index)
        except ProviderUnavailable as error:
            logger.info(
                "Catalog model enrichment postponed",
                extra={"job_id": index.job_id, "reason": str(error)},
            )
            if str(error) in ("invalid_output", "invalid_embedding"):
                cache.set(retry_key, True, 3600)
            else:
                cache.set(
                    "ai:catalog-provider-cooldown", True, 60 if str(error) == "rate_limit" else 300
                )
                break
        if attempted >= settings.AI_REMOTE_BATCH_SIZE:
            break


@shared_task
def clean_runs():
    now = timezone.now()
    AnalysisRun.objects.filter(
        status__in=[AnalysisRun.Status.PENDING, AnalysisRun.Status.RUNNING],
        updated_at__lt=now - timedelta(minutes=15),
    ).update(status=AnalysisRun.Status.FAILED, updated_at=now)
    AnalysisRun.objects.filter(created_at__lt=now - timedelta(days=7)).delete()
    ProviderUsage.objects.filter(created_at__lt=now - timedelta(days=30)).delete()
