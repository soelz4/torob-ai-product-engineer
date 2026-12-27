from urllib.parse import urlsplit

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework import serializers

from jobs.models import Job
from jobs.normalization import normalize
from jobs.serializers import JobSerializer

from .models import Application, Profile, Resume

User = get_user_model()


def password_errors(password, user):
    try:
        validate_password(password, user)
    except DjangoValidationError as exc:
        raise serializers.ValidationError({"password": exc.messages}) from exc


class SignupSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=150)
    password = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)
    full_name = serializers.CharField(max_length=150, required=False, allow_blank=True)

    def validate(self, attrs):
        attrs["email"] = attrs["email"].lower()
        candidate = User(
            username=attrs["email"], email=attrs["email"], first_name=attrs.get("full_name", "")
        )
        password_errors(attrs["password"], candidate)
        return attrs


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=150)
    password = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)
    password = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=150)


class PasswordResetSerializer(serializers.Serializer):
    uid = serializers.CharField(max_length=128)
    token = serializers.CharField(max_length=128)
    password = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)


class PasswordConfirmationSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)


def validate_http_url(value):
    if value and urlsplit(value).scheme not in ("http", "https"):
        raise serializers.ValidationError("Enter an HTTP or HTTPS address.")
    return value


class ProfileSerializer(serializers.ModelSerializer):
    skills = serializers.ListField(
        child=serializers.CharField(max_length=60, trim_whitespace=True),
        max_length=30,
        required=False,
    )
    salary_min = serializers.IntegerField(
        min_value=0, max_value=10**12, required=False, allow_null=True
    )

    class Meta:
        model = Profile
        fields = (
            "full_name",
            "headline",
            "location",
            "phone",
            "portfolio_url",
            "summary",
            "education",
            "work_history",
            "skills",
            "target_role",
            "preferred_location",
            "category",
            "experience",
            "workplace",
            "employment_type",
            "salary_min",
        )

    def validate_skills(self, values):
        return list({normalize(skill): skill for skill in values if normalize(skill)}.values())

    def validate_portfolio_url(self, value):
        return validate_http_url(value)


class ResumeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Resume
        fields = ("id", "label", "original_name", "size", "content_type", "created_at")
        read_only_fields = fields


class ResumeUploadSerializer(serializers.Serializer):
    file = serializers.FileField()
    label = serializers.CharField(max_length=150, required=False, allow_blank=True)


class SavedImportSerializer(serializers.Serializer):
    ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1, max_value=2**63 - 1), max_length=1000
    )


class ApplicationSerializer(serializers.ModelSerializer):
    job_id = serializers.PrimaryKeyRelatedField(
        source="job", queryset=Job.objects.all(), required=False, allow_null=True
    )
    resume_id = serializers.PrimaryKeyRelatedField(
        source="resume", queryset=Resume.objects.none(), required=False, allow_null=True
    )
    title = serializers.CharField(max_length=255, required=False)
    company_name = serializers.CharField(max_length=255, required=False)
    offer_salary = serializers.IntegerField(
        min_value=0, max_value=10**12, required=False, allow_null=True
    )

    class Meta:
        model = Application
        fields = (
            "id",
            "job_id",
            "resume_id",
            "title",
            "company_name",
            "source_url",
            "status",
            "applied_on",
            "follow_up_on",
            "offer_salary",
            "offer_deadline",
            "notes",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            self.fields["resume_id"].queryset = Resume.objects.filter(user=request.user)

    def validate_source_url(self, value):
        return validate_http_url(value)

    def validate(self, attrs):
        job = attrs.get("job")
        if self.instance:
            if "job" in attrs and attrs["job"] != self.instance.job:
                raise serializers.ValidationError({"job_id": "The linked job cannot be changed."})
        elif job:
            attrs["title"] = job.title
            attrs["company_name"] = job.company.name
            if not attrs.get("source_url"):
                attrs["source_url"] = (
                    job.listings.exclude(url="")
                    .order_by("-is_active", "-last_seen_at")
                    .values_list("url", flat=True)
                    .first()
                    or ""
                )
        elif not attrs.get("title") or not attrs.get("company_name"):
            raise serializers.ValidationError({"title": "Enter the job title and company."})
        if (
            attrs.get("status") == Application.Status.APPLIED
            and not attrs.get("applied_on")
            and not (self.instance and self.instance.applied_on)
        ):
            attrs["applied_on"] = timezone.localdate()
        return attrs


class RecommendationRequestSerializer(serializers.Serializer):
    use_provider = serializers.BooleanField(default=False)


class RecommendationSerializer(JobSerializer):
    ranking_score = serializers.FloatField(read_only=True)
    ranking_mode = serializers.CharField(read_only=True)
    match_score = serializers.IntegerField(read_only=True)
    match_reasons = serializers.SerializerMethodField()

    class Meta(JobSerializer.Meta):
        fields = JobSerializer.Meta.fields + (
            "match_score",
            "match_reasons",
            "ranking_score",
            "ranking_mode",
        )

    def get_match_reasons(self, job) -> list[str]:
        return [
            name
            for name in (
                "role",
                "skills",
                "location",
                "category",
                "experience",
                "workplace",
                "employment_type",
                "salary_min",
            )
            if getattr(job, f"match_{name}", 0)
        ]
