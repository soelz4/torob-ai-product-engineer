import uuid
from pathlib import Path

from django.conf import settings
from django.db import models, transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils import timezone

from jobs.models import Job


class Profile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="career_profile"
    )
    full_name = models.CharField(max_length=150, blank=True)
    headline = models.CharField(max_length=200, blank=True)
    location = models.CharField(max_length=150, blank=True)
    phone = models.CharField(max_length=40, blank=True)
    portfolio_url = models.URLField(max_length=1000, blank=True)
    summary = models.TextField(blank=True, max_length=2000)
    education = models.TextField(blank=True, max_length=2000)
    work_history = models.TextField(blank=True, max_length=4000)
    skills = models.JSONField(default=list, blank=True)
    target_role = models.CharField(max_length=200, blank=True)
    preferred_location = models.CharField(max_length=150, blank=True)
    category = models.CharField(max_length=150, blank=True)
    experience = models.CharField(
        max_length=20, choices=Job.Experience.choices, default=Job.Experience.UNKNOWN
    )
    workplace = models.CharField(
        max_length=20, choices=Job.Workplace.choices, default=Job.Workplace.UNKNOWN
    )
    employment_type = models.CharField(
        max_length=20, choices=Job.Employment.choices, default=Job.Employment.UNKNOWN
    )
    salary_min = models.PositiveBigIntegerField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)


def resume_upload_path(instance, filename):
    return f"resumes/{instance.user_id}/{instance.id}{Path(filename).suffix.lower()}"


class Resume(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="resumes"
    )
    label = models.CharField(max_length=150)
    original_name = models.CharField(max_length=200)
    file = models.FileField(upload_to=resume_upload_path, max_length=255)
    size = models.PositiveIntegerField()
    content_type = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]


@receiver(post_delete, sender=Resume)
def delete_resume_file(sender, instance, **kwargs):
    storage, name = instance.file.storage, instance.file.name
    if name:
        transaction.on_commit(lambda: storage.delete(name), robust=True)


class SavedJob(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_jobs"
    )
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="bookmarks")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["user", "job"], name="unique_user_saved_job")
        ]
        indexes = [models.Index(fields=["user", "-created_at"])]


class Application(models.Model):
    class Status(models.TextChoices):
        INTERESTED = "interested", "Interested"
        APPLIED = "applied", "Applied"
        INTERVIEW = "interview", "Interview"
        OFFER = "offer", "Offer received"
        ACCEPTED = "accepted", "Accepted"
        DECLINED = "declined", "Declined offer"
        REJECTED = "rejected", "Rejected"
        WITHDRAWN = "withdrawn", "Withdrawn"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="applications"
    )
    job = models.ForeignKey(
        Job, on_delete=models.SET_NULL, null=True, blank=True, related_name="applications"
    )
    resume = models.ForeignKey(
        Resume, on_delete=models.SET_NULL, null=True, blank=True, related_name="applications"
    )
    title = models.CharField(max_length=255)
    company_name = models.CharField(max_length=255)
    source_url = models.URLField(max_length=2000, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.INTERESTED)
    applied_on = models.DateField(null=True, blank=True)
    follow_up_on = models.DateField(null=True, blank=True)
    offer_salary = models.PositiveBigIntegerField(
        null=True, blank=True, help_text="Monthly Iranian tomans"
    )
    offer_deadline = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True, max_length=5000)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "job"],
                condition=models.Q(job__isnull=False),
                name="unique_user_job_application",
            )
        ]
        indexes = [models.Index(fields=["user", "status", "-updated_at"])]


class SavedSearch(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_searches"
    )
    name = models.CharField(max_length=100)
    filters = models.JSONField(default=dict, blank=True)
    alerts_enabled = models.BooleanField(default=True)
    alerts_since = models.DateTimeField(default=timezone.now)
    last_checked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["user", "name"], name="unique_user_search_name")
        ]


class CareerAlert(models.Model):
    class Kind(models.TextChoices):
        JOB_MATCH = "job_match", "New matching job"
        FOLLOW_UP = "follow_up", "Application follow-up"
        OFFER_DEADLINE = "offer_deadline", "Offer deadline"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="career_alerts"
    )
    kind = models.CharField(max_length=20, choices=Kind.choices)
    saved_search = models.ForeignKey(SavedSearch, on_delete=models.SET_NULL, null=True, blank=True)
    job = models.ForeignKey(Job, on_delete=models.SET_NULL, null=True, blank=True)
    application = models.ForeignKey(Application, on_delete=models.SET_NULL, null=True, blank=True)
    title = models.CharField(max_length=255)
    company_name = models.CharField(max_length=255)
    search_name = models.CharField(max_length=100, blank=True)
    due_on = models.DateField(null=True, blank=True)
    dedupe_key = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["user", "dedupe_key"], name="unique_user_career_alert")
        ]
        indexes = [
            models.Index(fields=["user", "-created_at"]),
            models.Index(fields=["user", "read_at"]),
        ]
