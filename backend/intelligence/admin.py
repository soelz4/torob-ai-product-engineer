from django.contrib import admin

from .models import DuplicateCandidate, JobIndex, ProviderUsage


@admin.register(DuplicateCandidate)
class DuplicateCandidateAdmin(admin.ModelAdmin):
    list_display = ("primary", "secondary", "similarity", "method", "status", "updated_at")
    list_filter = ("status", "method")
    list_editable = ("status",)
    readonly_fields = ("primary", "secondary", "similarity", "method", "updated_at")
    search_fields = ("primary__title", "secondary__title", "primary__company__name")

    def has_add_permission(self, request):
        return False


@admin.register(ProviderUsage)
class ProviderUsageAdmin(admin.ModelAdmin):
    list_display = (
        "created_at",
        "feature",
        "provider",
        "model",
        "status",
        "input_tokens",
        "output_tokens",
        "cost_usd",
        "latency_ms",
    )
    list_filter = ("provider", "model", "status", "feature")
    date_hierarchy = "created_at"
    readonly_fields = list_display

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(JobIndex)
class JobIndexAdmin(admin.ModelAdmin):
    list_display = ("job", "source_updated_at", "updated_at", "model_key", "extraction_key")
    readonly_fields = (
        "job",
        "source_updated_at",
        "updated_at",
        "model_key",
        "extraction_key",
        "content_hash",
        "extraction",
    )
    exclude = ("local_vector", "model_vector")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
