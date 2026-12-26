from django.core.management.base import BaseCommand, CommandError

from jobs.models import Source
from jobs.tasks import collect_source


class Command(BaseCommand):
    help = "Run a configured, enabled source synchronously."

    def add_arguments(self, parser):
        parser.add_argument("source", help="Slug of an enabled public source")

    def handle(self, *args, **options):
        try:
            source = Source.objects.exclude(adapter=Source.Adapter.DEMO).get(
                slug=options["source"], enabled=True
            )
        except Source.DoesNotExist as exc:
            raise CommandError("Source is disabled or not configured") from exc
        collect_source(source.pk)
        run = source.runs.first()
        if run and run.status in ("failed", "partial"):
            raise CommandError(f"{run.status}: {run.error}")
        self.stdout.write(
            self.style.SUCCESS(f"Collected {run.listings_seen if run else 0} listings")
        )
