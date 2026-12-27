import uuid

from django.conf import settings
from django.db import models
from pgvector.django import HnswIndex, VectorField

from jobs.models import Job

VECTOR_SIZE = 1536


class JobIndex(models.Model):
    job = models.OneToOneField(Job, on_delete=models.CASCADE, related_name="intelligence")
    content_hash = models.CharField(max_length=64)
    source_updated_at = models.DateTimeField()
    local_vector = VectorField(dimensions=VECTOR_SIZE)
    model_vector = VectorField(dimensions=VECTOR_SIZE, null=True, blank=True)
    model_key = models.CharField(max_length=64, blank=True)
    extraction_key = models.CharField(max_length=64, blank=True)
    extraction = models.JSONField(default=dict)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            HnswIndex(
                name="ai_local_vector_hnsw",
                fields=["local_vector"],
                opclasses=["vector_cosine_ops"],
                m=16,
                ef_construction=64,
            ),
            HnswIndex(
                name="ai_model_vector_hnsw",
                fields=["model_vector"],
                opclasses=["vector_cosine_ops"],
                m=16,
                ef_construction=64,
            ),
        ]


class DuplicateCandidate(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Needs review"
        CONFIRMED = "confirmed", "Same vacancy"
        DISMISSED = "dismissed", "Different vacancies"

    primary = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="duplicate_candidates")
    secondary = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="possible_duplicates")
    similarity = models.FloatField()
    method = models.CharField(max_length=20)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["primary", "secondary"], name="unique_duplicate_pair"),
            models.CheckConstraint(
                condition=models.Q(primary_id__lt=models.F("secondary_id")),
                name="duplicate_pair_order",
            ),
        ]
        indexes = [models.Index(fields=["status", "-similarity"])]


class AnalysisRun(models.Model):
    class Feature(models.TextChoices):
        MATCH = "match", "Résumé matching"
        GAP = "gap", "Skill gap analysis"
        OPTIMIZE = "optimize", "Résumé optimization"
        INTERVIEW = "interview", "Interview preparation"
        ROADMAP = "roadmap", "Career roadmap"
        COMPARISON = "comparison", "Intelligent comparison"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RUNNING = "running", "Running"
        COMPLETE = "complete", "Complete"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ai_analyses"
    )
    resume = models.ForeignKey("career.Resume", null=True, blank=True, on_delete=models.CASCADE)
    feature = models.CharField(max_length=20, choices=Feature.choices)
    language = models.CharField(max_length=2, choices=[("fa", "Persian"), ("en", "English")])
    job_ids = models.JSONField(default=list)
    use_provider = models.BooleanField(default=False)
    input_key = models.CharField(max_length=64)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    result = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "input_key", "-created_at"]),
            models.Index(fields=["status", "updated_at"]),
        ]


class ProviderUsage(models.Model):
    feature = models.CharField(max_length=40)
    provider = models.CharField(max_length=80)
    model = models.CharField(max_length=200)
    status = models.CharField(max_length=20)
    input_tokens = models.PositiveIntegerField(null=True)
    output_tokens = models.PositiveIntegerField(null=True)
    cost_usd = models.DecimalField(max_digits=16, decimal_places=8, null=True)
    latency_ms = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
