from rest_framework import serializers

from .models import Company, Job, Listing


class ListingSerializer(serializers.ModelSerializer):
    source = serializers.CharField(source="source.slug")
    source_name = serializers.CharField(source="source.name")

    class Meta:
        model = Listing
        fields = ("source", "source_name", "url", "published_at", "valid_through")


class CompanySerializer(serializers.ModelSerializer):
    active_jobs = serializers.IntegerField(read_only=True)

    class Meta:
        model = Company
        fields = ("id", "name", "website", "description", "active_jobs")


class JobSerializer(serializers.ModelSerializer):
    semantic_score = serializers.FloatField(read_only=True)
    company = CompanySerializer(read_only=True)
    listings = ListingSerializer(many=True, source="active_listings", read_only=True)

    class Meta:
        model = Job
        fields = (
            "id",
            "title",
            "company",
            "description",
            "location",
            "category",
            "employment_type",
            "experience",
            "workplace",
            "salary_min",
            "salary_max",
            "published_at",
            "listings",
            "semantic_score",
        )
