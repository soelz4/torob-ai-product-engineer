from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Avg, Count, F, Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from career.models import Profile
from career.views_base import PrivateResponseMixin, PrivateView
from jobs.querysets import active_jobs

from .catalog import job_insight
from .models import AnalysisRun, JobIndex, ProviderUsage
from .provider import configured, digest, model_key
from .serializers import AIStatusSerializer, AnalysisRequestSerializer, AnalysisRunSerializer
from .tasks import process_analysis

OBJECT_RESPONSE = {"type": "object", "additionalProperties": True}


class StatusView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "ai_read"

    @extend_schema(responses=AIStatusSerializer)
    def get(self, request):
        indexes = JobIndex.objects.filter(
            job__in=active_jobs(), source_updated_at=F("job__updated_at")
        )
        key = model_key("embedding")
        return Response(
            {
                "chat_configured": configured("chat"),
                "embeddings_configured": configured("embedding"),
                "private_provider_allowed": bool(
                    settings.AI_ALLOW_PRIVATE_DATA
                    and (configured("chat") or configured("embedding"))
                ),
                "private_ranking_allowed": bool(
                    settings.AI_ALLOW_PRIVATE_DATA and configured("embedding")
                ),
                "indexed_jobs": indexes.count(),
                "model_indexed_jobs": indexes.filter(model_key=key).count() if key else 0,
            }
        )


class JobInsightView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "ai_read"

    @extend_schema(responses={200: OBJECT_RESPONSE})
    def get(self, request, job_id):
        job = get_object_or_404(active_jobs().select_related("company"), pk=job_id)
        return Response(job_insight(job))


def dispatch(run_id):
    try:
        process_analysis.apply_async(args=[str(run_id)], retry=False)
    except Exception:
        # Keep document parsing out of web workers if the broker is unavailable.
        AnalysisRun.objects.filter(pk=run_id, status=AnalysisRun.Status.PENDING).update(
            status=AnalysisRun.Status.FAILED, updated_at=timezone.now()
        )


class AnalysisListView(PrivateResponseMixin, generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = AnalysisRunSerializer
    queryset = AnalysisRun.objects.none()
    filter_backends = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "ai_analysis"

    def get_queryset(self):
        return AnalysisRun.objects.filter(user=self.request.user)

    def get_throttles(self):
        self.throttle_scope = "ai_analysis" if self.request.method == "POST" else "ai_read"
        return super().get_throttles()

    @extend_schema(
        request=AnalysisRequestSerializer,
        responses={200: AnalysisRunSerializer, 201: AnalysisRunSerializer},
    )
    def post(self, request):
        serializer = AnalysisRequestSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        attrs = serializer.validated_data
        with transaction.atomic():
            get_user_model().objects.select_for_update(no_key=True).get(pk=request.user.pk)
            profile_version = (
                Profile.objects.filter(user=request.user)
                .values_list("updated_at", flat=True)
                .first()
            )
            key = digest(
                [
                    "analysis-v2",
                    attrs["feature"],
                    attrs["language"],
                    attrs["job_ids"],
                    attrs["job_versions"],
                    attrs["resume_id"],
                    profile_version,
                    [model_key("chat"), model_key("embedding")]
                    if attrs["use_provider"]
                    else "local",
                ]
            )
            runs = self.get_queryset()
            existing = runs.filter(
                input_key=key,
                status__in=[
                    AnalysisRun.Status.PENDING,
                    AnalysisRun.Status.RUNNING,
                    AnalysisRun.Status.COMPLETE,
                ],
                created_at__gte=timezone.now() - timedelta(hours=24),
            )
            if attrs["use_provider"]:
                existing = existing.filter(
                    ~Q(status=AnalysisRun.Status.COMPLETE, result__mode="local")
                    | Q(created_at__gte=timezone.now() - timedelta(minutes=5))
                )
            existing = existing.first()
            if existing:
                return Response(AnalysisRunSerializer(existing).data)
            if (
                runs.filter(
                    status__in=[AnalysisRun.Status.PENDING, AnalysisRun.Status.RUNNING]
                ).count()
                >= 5
            ):
                raise ValidationError({"detail": "Wait for your existing analyses to finish."})
            run = AnalysisRun.objects.create(
                user=request.user,
                resume=attrs["resume"],
                feature=attrs["feature"],
                language=attrs["language"],
                job_ids=attrs["job_ids"],
                use_provider=attrs["use_provider"],
                input_key=key,
            )
            transaction.on_commit(lambda: dispatch(run.pk))
        run.refresh_from_db()
        return Response(AnalysisRunSerializer(run).data, status=status.HTTP_201_CREATED)


class AnalysisDetailView(PrivateView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "ai_read"

    @extend_schema(responses=AnalysisRunSerializer)
    def get(self, request, pk):
        return Response(
            AnalysisRunSerializer(get_object_or_404(AnalysisRun, user=request.user, pk=pk)).data
        )

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        get_object_or_404(AnalysisRun, user=request.user, pk=pk).delete()
        return Response(status=204)


class UsageView(PrivateView):
    permission_classes = [IsAdminUser]

    @extend_schema(responses={200: OBJECT_RESPONSE})
    def get(self, request):
        since = timezone.now() - timedelta(days=30)
        groups = (
            ProviderUsage.objects.filter(created_at__gte=since)
            .order_by()
            .values("provider", "model", "feature", "status")
            .annotate(
                requests=Count("pk"),
                total_input_tokens=Sum("input_tokens"),
                total_output_tokens=Sum("output_tokens"),
                total_cost_usd=Sum("cost_usd"),
                priced_requests=Count("cost_usd"),
                average_latency_ms=Avg("latency_ms"),
            )
        )
        return Response({"window_days": 30, "usage": list(groups)})
