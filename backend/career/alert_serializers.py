from django.utils import timezone
from rest_framework import serializers

from jobs.filters import JobFilter
from jobs.models import Job

from .models import CareerAlert, SavedSearch


class SavedSearchSerializer(serializers.ModelSerializer):
    filters = serializers.DictField(child=serializers.CharField(max_length=255, allow_blank=True))

    class Meta:
        model = SavedSearch
        fields = (
            "id",
            "name",
            "filters",
            "alerts_enabled",
            "created_at",
            "updated_at",
            "last_checked_at",
        )
        read_only_fields = ("id", "created_at", "updated_at", "last_checked_at")

    def validate_filters(self, value):
        allowed = set(JobFilter.base_filters) - {"ids"}
        if set(value) - allowed:
            raise serializers.ValidationError("Unknown search filter.")
        filters = {key: item for key, item in value.items() if item}
        for key, maximum in (
            ("company", 2**63 - 1),
            ("salary_min", 10**12),
            ("salary_max", 10**12),
        ):
            if key in filters:
                item = filters[key]
                if (
                    not item.isascii()
                    or not item.isdecimal()
                    or len(item) > 19
                    or int(item) > maximum
                ):
                    raise serializers.ValidationError({key: "Enter a valid whole number."})
                filters[key] = str(int(item))
        if (
            "salary_min" in filters
            and "salary_max" in filters
            and int(filters["salary_min"]) > int(filters["salary_max"])
        ):
            raise serializers.ValidationError("Minimum salary must not exceed maximum salary.")
        job_filter = JobFilter(filters, queryset=Job.objects.none())
        if not job_filter.is_valid():
            raise serializers.ValidationError(job_filter.errors)
        return filters

    def validate_name(self, value):
        existing = SavedSearch.objects.filter(user=self.context["request"].user, name=value)
        if self.instance:
            existing = existing.exclude(pk=self.instance.pk)
        if existing.exists():
            raise serializers.ValidationError("You already have a saved search with this name.")
        return value

    def update(self, instance, validated_data):
        # Changes to sort order alone do not affect which jobs qualify for alerts.
        previous = {key: value for key, value in instance.filters.items() if key != "ordering"}
        current = {
            key: value
            for key, value in validated_data.get("filters", instance.filters).items()
            if key != "ordering"
        }
        reenabled = (
            validated_data.get("alerts_enabled", instance.alerts_enabled)
            and not instance.alerts_enabled
        )
        if previous != current or reenabled:
            validated_data.update(alerts_since=timezone.now(), last_checked_at=None)
        return super().update(instance, validated_data)


class CareerAlertSerializer(serializers.ModelSerializer):
    saved_search_id = serializers.IntegerField(read_only=True, allow_null=True)
    job_id = serializers.IntegerField(read_only=True, allow_null=True)
    application_id = serializers.IntegerField(read_only=True, allow_null=True)

    class Meta:
        model = CareerAlert
        fields = (
            "id",
            "kind",
            "saved_search_id",
            "job_id",
            "application_id",
            "title",
            "company_name",
            "search_name",
            "due_on",
            "created_at",
            "read_at",
        )
        read_only_fields = fields


class UnreadCountSerializer(serializers.Serializer):
    count = serializers.IntegerField(min_value=0)
