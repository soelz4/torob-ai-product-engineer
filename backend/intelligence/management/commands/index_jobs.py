from django.core.management.base import BaseCommand

from intelligence.catalog import find_duplicates, index_local
from intelligence.tasks import refresh_catalog
from jobs.querysets import active_jobs


class Command(BaseCommand):
    help = "Refresh local catalog vectors and queue optional model enrichment."

    def add_arguments(self, parser):
        parser.add_argument("--all", action="store_true", help="Index all active jobs locally.")

    def handle(self, *args, **options):
        if options["all"]:
            count = 0
            for job in active_jobs().select_related("company").iterator(chunk_size=100):
                if index := index_local(job):
                    find_duplicates(index)
                    count += 1
            self.stdout.write(f"Indexed {count} active jobs.")
        else:
            refresh_catalog()
