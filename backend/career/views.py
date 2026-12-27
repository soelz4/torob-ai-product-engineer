from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, F
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from intelligence.models import JobIndex
from intelligence.provider import ProviderUnavailable, embed, model_key
from intelligence.text import redact
from jobs.models import Job
from jobs.querysets import active_jobs, with_job_details
from jobs.serializers import JobSerializer

from .models import Application, Profile, Resume, SavedJob
from .recommendations import recommended_jobs
from .serializers import (
    ApplicationSerializer,
    ProfileSerializer,
    RecommendationRequestSerializer,
    RecommendationSerializer,
    ResumeSerializer,
    ResumeUploadSerializer,
    SavedImportSerializer,
)
from .uploads import validate_resume
from .views_base import PrivateResponseMixin, PrivateView

User = get_user_model()
MAX_RESUMES = 5
MAX_BOOKMARKS = 1000


class ProfileView(PrivateView):
    @extend_schema(responses=ProfileSerializer)
    def get(self, request):
        profile = Profile.objects.filter(user=request.user).first() or Profile(user=request.user)
        return Response(ProfileSerializer(profile).data)

    @extend_schema(request=ProfileSerializer, responses=ProfileSerializer)
    def patch(self, request):
        with transaction.atomic():
            profile, _ = Profile.objects.get_or_create(user=request.user)
            serializer = ProfileSerializer(profile, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
        return Response(serializer.data)


class ResumeListView(PrivateView):
    parser_classes = [MultiPartParser, FormParser]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "resumes"

    def get_throttles(self):
        return super().get_throttles() if self.request.method == "POST" else []

    @extend_schema(responses=ResumeSerializer(many=True))
    def get(self, request):
        return Response(ResumeSerializer(Resume.objects.filter(user=request.user), many=True).data)

    @extend_schema(request=ResumeUploadSerializer, responses={201: ResumeSerializer})
    def post(self, request):
        serializer = ResumeUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        upload = serializer.validated_data["file"]
        original_name, content_type = validate_resume(upload)
        resume = Resume(
            user=request.user,
            label=serializer.validated_data.get("label") or Path(original_name).stem[:150],
            original_name=original_name,
            file=upload,
            size=upload.size,
            content_type=content_type,
        )
        try:
            with transaction.atomic():
                User.objects.select_for_update().get(pk=request.user.pk)
                if Resume.objects.filter(user=request.user).count() >= MAX_RESUMES:
                    raise ValidationError({"file": f"You can store up to {MAX_RESUMES} resumes."})
                resume.save()
        except Exception:
            if resume.file and resume.file._committed:
                resume.file.storage.delete(resume.file.name)
            raise
        return Response(ResumeSerializer(resume).data, status=status.HTTP_201_CREATED)


class ResumeDetailView(PrivateView):
    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        get_object_or_404(Resume, pk=pk, user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ResumeDownloadView(PrivateView):
    @extend_schema(responses={(200, "application/octet-stream"): bytes})
    def get(self, request, pk):
        resume = get_object_or_404(Resume, pk=pk, user=request.user)
        try:
            file = resume.file.open("rb")
        except FileNotFoundError as exc:
            raise NotFound("The resume file is unavailable.") from exc
        return FileResponse(
            file,
            as_attachment=True,
            filename=resume.original_name,
            content_type=resume.content_type,
        )


class SavedJobsView(PrivateResponseMixin, generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = JobSerializer
    filter_backends = []
    queryset = Job.objects.none()

    def get_queryset(self):
        return with_job_details(
            Job.objects.filter(bookmarks__user=self.request.user).order_by(
                "-bookmarks__created_at", "-id"
            )
        )


class SavedJobDetailView(PrivateView):
    @extend_schema(request=None, responses={204: None})
    def put(self, request, job_id):
        job = get_object_or_404(Job, pk=job_id)
        with transaction.atomic():
            User.objects.select_for_update().get(pk=request.user.pk)
            bookmarks = SavedJob.objects.filter(user=request.user)
            if not bookmarks.filter(job=job).exists():
                if bookmarks.count() >= MAX_BOOKMARKS:
                    raise ValidationError({"detail": "Your saved jobs list is full."})
                SavedJob.objects.create(user=request.user, job=job)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(responses={204: None})
    def delete(self, request, job_id):
        SavedJob.objects.filter(user=request.user, job_id=job_id).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class SavedImportView(PrivateView):
    @extend_schema(
        request=SavedImportSerializer,
        responses={
            200: {
                "type": "object",
                "properties": {"saved_ids": {"type": "array", "items": {"type": "integer"}}},
            }
        },
    )
    def post(self, request):
        serializer = SavedImportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            User.objects.select_for_update().get(pk=request.user.pk)
            existing = SavedJob.objects.filter(user=request.user)
            remaining = MAX_BOOKMARKS - existing.count()
            ids = (
                list(
                    Job.objects.filter(pk__in=serializer.validated_data["ids"])
                    .exclude(bookmarks__user=request.user)
                    .values_list("id", flat=True)[:remaining]
                )
                if remaining > 0
                else []
            )
            SavedJob.objects.bulk_create(
                [SavedJob(user=request.user, job_id=pk) for pk in ids], ignore_conflicts=True
            )
            saved_ids = list(existing.values_list("job_id", flat=True))
        return Response({"saved_ids": saved_ids})


class RecommendationView(PrivateResponseMixin, generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = RecommendationSerializer
    filter_backends = []
    queryset = Job.objects.none()

    def get_queryset(self):
        profile = Profile.objects.filter(user=self.request.user).first() or Profile(
            user=self.request.user
        )
        key = model_key("embedding")
        vector = None
        if getattr(self, "use_provider", False) and settings.AI_ALLOW_PRIVATE_DATA and key:
            text = redact(
                " ".join([profile.target_role or profile.headline, *profile.skills]),
                (profile.full_name, self.request.user.first_name, self.request.user.last_name),
            ).strip()
            if (
                text
                and JobIndex.objects.filter(
                    job__in=active_jobs(),
                    model_key=key,
                    source_updated_at=F("job__updated_at"),
                    model_vector__isnull=False,
                ).exists()
            ):
                try:
                    vector = embed(text, feature="personalized_ranking", timeout=4)
                except ProviderUnavailable:
                    pass
        return recommended_jobs(
            profile,
            smart=self.request.method == "POST" or self.request.query_params.get("smart") == "true",
            model_vector=vector,
            embedding_key=key,
        )

    def get_throttles(self):
        if self.request.method == "POST":
            self.throttle_scope = "ai_analysis"
            return [ScopedRateThrottle()]
        return super().get_throttles()

    @extend_schema(
        request=RecommendationRequestSerializer, responses=RecommendationSerializer(many=True)
    )
    def post(self, request, *args, **kwargs):
        serializer = RecommendationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.use_provider = serializer.validated_data["use_provider"]
        return self.list(request, *args, **kwargs)


class ApplicationViewSet(PrivateResponseMixin, viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = ApplicationSerializer
    filterset_fields = ["status"]
    queryset = Application.objects.none()

    def get_queryset(self):
        return Application.objects.filter(user=self.request.user).select_related("resume", "job")

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        job = serializer.validated_data.get("job")
        with transaction.atomic():
            User.objects.select_for_update().get(pk=request.user.pk)
            if job:
                existing = self.get_queryset().filter(job=job).first()
                if existing:
                    return Response(self.get_serializer(existing).data)
            serializer.save(user=request.user)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @extend_schema(responses={200: {"type": "object", "additionalProperties": {"type": "integer"}}})
    @action(detail=False, methods=["get"], filter_backends=[], pagination_class=None)
    def stats(self, request):
        return Response(
            {
                row["status"]: row["count"]
                for row in self.get_queryset()
                .order_by()
                .values("status")
                .annotate(count=Count("pk"))
            }
        )
