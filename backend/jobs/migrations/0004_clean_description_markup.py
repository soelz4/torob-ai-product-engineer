from django.db import migrations
from django.utils import timezone

from jobs.normalization import description_text, normalize


def clean_descriptions(apps, schema_editor):
    Job = apps.get_model("jobs", "Job")
    jobs = (
        Job.objects.using(schema_editor.connection.alias)
        .filter(description__regex=r"<[/]?[a-zA-Z][^>]*>|&lt;[/]?[a-zA-Z]")
        .select_related("company")
    )
    for job in jobs.iterator(chunk_size=200):
        description = description_text(job.description)
        if description != job.description:
            job.description = description
            job.search_text = normalize(
                f"{job.title} {job.company.name} {job.location} {job.category} {description}"
            )
            job.updated_at = timezone.now()
            job.save(update_fields=["description", "search_text", "updated_at"])


class Migration(migrations.Migration):
    dependencies = [("jobs", "0003_alter_job_created_at")]
    operations = [migrations.RunPython(clean_descriptions, migrations.RunPython.noop)]
