from urllib.parse import urlsplit

from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVector
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from collector.adapters import ADAPTERS


class Source(models.Model):
    class Adapter(models.TextChoices):
        JOBVISION = "jobvision", "JobVision"
        JOBINJA = "jobinja", "Jobinja"
        KARBOOM = "karboom", "Karboom"
        QUERA = "quera", "Quera"
        DEMO = "demo", "Demo"

    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=100)
    adapter = models.CharField(max_length=20, choices=Adapter.choices)
    start_urls = models.JSONField(default=list, blank=True)
    enabled = models.BooleanField(default=False, help_text="Enable only with source authorization.")
    delay_seconds = models.PositiveIntegerField(default=3, validators=[MinValueValidator(2)])
    max_pages = models.PositiveIntegerField(
        default=50, validators=[MinValueValidator(1), MaxValueValidator(200)]
    )

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        if self.adapter == self.Adapter.DEMO:
            if self.enabled:
                raise ValidationError({"enabled": "Demo data cannot be crawled."})
            return
        adapter = ADAPTERS.get(self.adapter)
        if not isinstance(self.start_urls, list) or any(
            not isinstance(url, str) or not adapter or not adapter.allowed(url)
            for url in self.start_urls
        ):
            raise ValidationError(
                {"start_urls": "Enter a list of HTTPS URLs on the source's public domain."}
            )
        if self.enabled and not self.start_urls:
            raise ValidationError({"start_urls": "At least one authorized start URL is required."})
        if len({urlsplit(url).netloc for url in self.start_urls}) > 1:
            raise ValidationError({"start_urls": "Use a single hostname for each source."})


class Company(models.Model):
    name = models.CharField(max_length=255)
    normalized_name = models.CharField(max_length=255, unique=True)
    website = models.URLField(max_length=1000, blank=True)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.name


class Job(models.Model):
    class Employment(models.TextChoices):
        FULL_TIME = "full_time", "Full-time"
        PART_TIME = "part_time", "Part-time"
        CONTRACT = "contract", "Contract"
        INTERNSHIP = "internship", "Internship"
        UNKNOWN = "unknown", "Unspecified"

    class Experience(models.TextChoices):
        ENTRY = "entry", "Entry level"
        MID = "mid", "Mid level"
        SENIOR = "senior", "Senior"
        LEAD = "lead", "Lead / manager"
        UNKNOWN = "unknown", "Unspecified"

    class Workplace(models.TextChoices):
        ONSITE = "onsite", "On-site"
        HYBRID = "hybrid", "Hybrid"
        REMOTE = "remote", "Remote"
        UNKNOWN = "unknown", "Unspecified"

    fingerprint = models.CharField(max_length=64, unique=True)
    company = models.ForeignKey(Company, on_delete=models.PROTECT, related_name="jobs")
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    location = models.CharField(max_length=150, blank=True, db_index=True)
    category = models.CharField(max_length=150, blank=True, db_index=True)
    employment_type = models.CharField(
        max_length=20, choices=Employment.choices, default=Employment.UNKNOWN, db_index=True
    )
    experience = models.CharField(
        max_length=20, choices=Experience.choices, default=Experience.UNKNOWN, db_index=True
    )
    workplace = models.CharField(
        max_length=20, choices=Workplace.choices, default=Workplace.UNKNOWN, db_index=True
    )
    salary_min = models.PositiveBigIntegerField(
        null=True, blank=True, help_text="Monthly Iranian tomans"
    )
    salary_max = models.PositiveBigIntegerField(
        null=True, blank=True, help_text="Monthly Iranian tomans"
    )
    published_at = models.DateTimeField(null=True, blank=True, db_index=True)
    search_text = models.TextField(blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = [models.F("published_at").desc(nulls_last=True), "-id"]
        indexes = [GinIndex(SearchVector("search_text", config="simple"), name="job_search_gin")]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(salary_min__isnull=True)
                | models.Q(salary_max__isnull=True)
                | models.Q(salary_max__gte=models.F("salary_min")),
                name="job_salary_range_valid",
            )
        ]

    def __str__(self):
        return self.title


class Listing(models.Model):
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="listings")
    source = models.ForeignKey(Source, on_delete=models.PROTECT, related_name="listings")
    external_id = models.CharField(max_length=255)
    url = models.URLField(max_length=2000, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    valid_through = models.DateTimeField(null=True, blank=True, db_index=True)
    last_seen_at = models.DateTimeField()
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["source", "external_id"], name="unique_source_listing")
        ]
        indexes = [models.Index(fields=["source", "is_active", "last_seen_at"])]


class CrawlRun(models.Model):
    class Status(models.TextChoices):
        RUNNING = "running", "Running"
        SUCCESS = "success", "Success"
        PARTIAL = "partial", "Partial"
        FAILED = "failed", "Failed"

    source = models.ForeignKey(Source, on_delete=models.PROTECT, related_name="runs")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.RUNNING)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    listings_seen = models.PositiveIntegerField(default=0)
    error = models.TextField(blank=True)

    class Meta:
        ordering = ["-started_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["source"],
                condition=models.Q(status="running"),
                name="one_running_crawl_per_source",
            )
        ]
