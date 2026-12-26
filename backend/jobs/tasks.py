import json
import logging
import subprocess
import sys
from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import CrawlRun, Listing, Source
from .normalization import normalize_posting
from .services import upsert_listing

logger = logging.getLogger(__name__)


@shared_task
def schedule_collection():
    for pk in (
        Source.objects.filter(enabled=True)
        .exclude(adapter=Source.Adapter.DEMO)
        .values_list("pk", flat=True)
    ):
        collect_source.delay(pk)


@shared_task
def expire_jobs():
    return Listing.objects.filter(is_active=True, valid_through__lte=timezone.now()).update(
        is_active=False
    )


@shared_task
def collect_source(source_id):
    with transaction.atomic():
        source = Source.objects.select_for_update().get(pk=source_id)
        if not source.enabled or source.adapter == Source.Adapter.DEMO:
            return
        runs = CrawlRun.objects.filter(source=source, status=CrawlRun.Status.RUNNING)
        runs.filter(started_at__lt=timezone.now() - timedelta(minutes=20)).update(
            status=CrawlRun.Status.FAILED, finished_at=timezone.now(), error="Run timed out"
        )
        if runs.exists():
            return
        run = CrawlRun.objects.create(source=source)
    errors = []
    count = 0
    try:
        # Reserve a portion of the crawl budget for revisiting existing listings.
        check_count = source.max_pages // 4
        previous = list(
            source.listings.filter(is_active=True)
            .exclude(url="")
            .order_by("last_seen_at")
            .values_list("url", flat=True)[:check_count]
        )
        config = {
            "adapter": source.adapter,
            "urls": list(dict.fromkeys(previous + source.start_urls)),
            "known_urls": list(
                source.listings.filter(is_active=True).exclude(url="").values_list("url", flat=True)
            ),
            "delay": source.delay_seconds,
            "limit": source.max_pages,
            "user_agent": settings.CRAWLER_USER_AGENT,
        }
        process = subprocess.run(
            [sys.executable, "-m", "collector.runner"],
            input=json.dumps(config),
            capture_output=True,
            text=True,
            timeout=840,
            cwd=settings.BASE_DIR,
            check=False,
        )
        result = json.loads(process.stdout)
        errors.extend(result["errors"])
        for entry in result["postings"]:
            try:
                posting = normalize_posting(entry["url"], entry["data"], source.adapter)
                if posting is None:
                    errors.append(f"Invalid posting: {entry['url']}")
                    continue
                upsert_listing(source, posting)
                count += 1
            except (ValueError, TypeError, KeyError) as exc:
                errors.append(f"Invalid posting: {exc}")
        source.listings.filter(url__in=result["expired"]).update(is_active=False)
        if not count and not result["expired"] and not errors:
            errors.append("No job postings found")
        if process.returncode and not errors:
            errors.append(f"Crawler exited with code {process.returncode}")
    except Exception as exc:
        logger.exception("Collection failed", extra={"source": source.slug})
        errors.append(str(exc))
    finally:
        run.status = (
            CrawlRun.Status.PARTIAL
            if errors and count
            else CrawlRun.Status.FAILED
            if errors
            else CrawlRun.Status.SUCCESS
        )
        run.listings_seen = count
        run.error = "\n".join(errors)[:10000]
        run.finished_at = timezone.now()
        run.save(update_fields=["status", "listings_seen", "error", "finished_at"])
        logger.info(
            "Collection finished",
            extra={"source": source.slug, "status": run.status, "listings_seen": count},
        )
