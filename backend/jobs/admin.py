from django.contrib import admin

from .models import Company, CrawlRun, Job, Listing, Source


@admin.register(Source)
class SourceAdmin(admin.ModelAdmin):
    list_display = ("name", "adapter", "enabled", "delay_seconds", "max_pages")
    list_filter = ("enabled", "adapter")


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    search_fields = ("name",)
    readonly_fields = ("name", "normalized_name")

    def has_add_permission(self, request):
        return False


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = ("title", "company", "location", "published_at")
    search_fields = ("title", "company__name")
    list_filter = ("employment_type", "experience", "workplace")
    readonly_fields = tuple(field.name for field in Job._meta.fields)

    def has_add_permission(self, request):
        return False


@admin.register(Listing)
class ListingAdmin(admin.ModelAdmin):
    list_display = ("job", "source", "is_active", "last_seen_at")
    list_filter = ("source", "is_active")
    search_fields = ("job__title", "external_id")
    readonly_fields = tuple(
        field.name for field in Listing._meta.fields if field.name != "is_active"
    )

    def has_add_permission(self, request):
        return False


@admin.register(CrawlRun)
class CrawlRunAdmin(admin.ModelAdmin):
    list_display = ("source", "status", "started_at", "finished_at", "listings_seen")
    list_filter = ("status", "source")
    readonly_fields = ("source", "status", "started_at", "finished_at", "listings_seen", "error")

    def has_add_permission(self, request):
        return False
