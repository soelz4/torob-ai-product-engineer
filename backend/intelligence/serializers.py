from django.conf import settings
from rest_framework import serializers

from career.models import Resume
from jobs.querysets import active_jobs

from .models import AnalysisRun


class AnalysisRequestSerializer(serializers.Serializer):
    feature = serializers.ChoiceField(choices=AnalysisRun.Feature.choices)
    language = serializers.ChoiceField(choices=["fa", "en"], default="fa")
    job_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1, max_value=2**63 - 1),
        max_length=3,
        required=False,
        default=list,
    )
    resume_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    use_provider = serializers.BooleanField(default=False)

    def validate(self, attrs):
        ids = list(dict.fromkeys(attrs["job_ids"]))
        feature = attrs["feature"]
        if feature == AnalysisRun.Feature.COMPARISON:
            if not 2 <= len(ids) <= 3:
                raise serializers.ValidationError({"job_ids": "Select two or three active jobs."})
        elif (
            feature
            in (AnalysisRun.Feature.MATCH, AnalysisRun.Feature.GAP, AnalysisRun.Feature.INTERVIEW)
            and len(ids) != 1
        ):
            raise serializers.ValidationError({"job_ids": "Select one active job."})
        elif len(ids) > 1:
            raise serializers.ValidationError({"job_ids": "Select at most one active job."})
        jobs = list(active_jobs().filter(pk__in=ids).values_list("id", "updated_at"))
        if len(jobs) != len(ids):
            raise serializers.ValidationError({"job_ids": "One or more jobs are unavailable."})
        resume = None
        if attrs["resume_id"]:
            resume = Resume.objects.filter(
                pk=attrs["resume_id"], user=self.context["request"].user
            ).first()
            if not resume:
                raise serializers.ValidationError({"resume_id": "Selected résumé is unavailable."})
        attrs.update(job_ids=ids, job_versions=sorted(jobs), resume=resume)
        if not settings.AI_ALLOW_PRIVATE_DATA:
            attrs["use_provider"] = False
        return attrs


class AnalysisRunSerializer(serializers.ModelSerializer):
    resume_id = serializers.UUIDField(read_only=True, allow_null=True)

    class Meta:
        model = AnalysisRun
        fields = (
            "id",
            "feature",
            "language",
            "job_ids",
            "resume_id",
            "use_provider",
            "status",
            "result",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class AIStatusSerializer(serializers.Serializer):
    chat_configured = serializers.BooleanField()
    embeddings_configured = serializers.BooleanField()
    private_provider_allowed = serializers.BooleanField()
    private_ranking_allowed = serializers.BooleanField()
    indexed_jobs = serializers.IntegerField()
    model_indexed_jobs = serializers.IntegerField()
