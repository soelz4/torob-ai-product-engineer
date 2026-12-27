import logging
from itertools import batched

from celery import shared_task

from .alerts import scan_application_reminders, scan_saved_search
from .models import SavedSearch

logger = logging.getLogger(__name__)


@shared_task
def schedule_alerts():
    searches = SavedSearch.objects.filter(alerts_enabled=True).order_by("pk")
    for ids in batched(searches.values_list("pk", flat=True).iterator(chunk_size=200), 50):
        scan_searches.delay(list(ids))
    collect_reminders.delay()


@shared_task
def scan_searches(search_ids):
    for search_id in search_ids:
        try:
            scan_saved_search(search_id)
        except Exception:
            logger.exception("Saved search alert scan failed", extra={"search_id": search_id})


@shared_task
def collect_reminders():
    scan_application_reminders()
