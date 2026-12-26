from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q

from jobs.models import Company, CrawlRun, Job, Listing, Source


class Command(BaseCommand):
    help = "Remove fictional demo sources and data without removing jobs from live sources."

    @transaction.atomic
    def handle(self, *args, **options):
        sources = Source.objects.filter(adapter=Source.Adapter.DEMO)
        listings = Listing.objects.filter(source__in=sources)
        job_ids = list(listings.values_list("job_id", flat=True).distinct())
        candidates = Job.objects.filter(
            Q(pk__in=job_ids) | Q(company__normalized_name__startswith="demo:")
        )
        company_ids = list(candidates.values_list("company_id", flat=True).distinct())
        removed_listings, _ = listings.delete()
        removed_jobs, _ = candidates.filter(listings__isnull=True).delete()
        removed_companies, _ = Company.objects.filter(
            Q(pk__in=company_ids) | Q(normalized_name__startswith="demo:"), jobs__isnull=True
        ).delete()
        CrawlRun.objects.filter(source__in=sources).delete()
        sources.delete()
        self.stdout.write(
            self.style.SUCCESS(
                f"Removed {removed_listings} demo listings, {removed_jobs} demo jobs and {removed_companies} demo companies."
            )
        )
