from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .alert_serializers import CareerAlertSerializer, SavedSearchSerializer, UnreadCountSerializer
from .models import CareerAlert, SavedSearch
from .views_base import PrivateResponseMixin

MAX_SAVED_SEARCHES = 20
User = get_user_model()


class SavedSearchViewSet(PrivateResponseMixin, viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = SavedSearchSerializer
    filter_backends = []
    pagination_class = None
    queryset = SavedSearch.objects.none()

    def get_queryset(self):
        queryset = SavedSearch.objects.filter(user=self.request.user)
        if self.action in ("update", "partial_update"):
            queryset = queryset.select_for_update()
        return queryset

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        User.objects.select_for_update(no_key=True).get(pk=request.user.pk)
        if self.get_queryset().count() >= MAX_SAVED_SEARCHES:
            raise ValidationError({"detail": f"You can save up to {MAX_SAVED_SEARCHES} searches."})
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        User.objects.select_for_update(no_key=True).get(pk=request.user.pk)
        return super().update(request, *args, **kwargs)


class CareerAlertViewSet(PrivateResponseMixin, viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = CareerAlertSerializer
    filterset_fields = {"read_at": ["isnull"]}
    queryset = CareerAlert.objects.none()

    def get_queryset(self):
        return CareerAlert.objects.filter(user=self.request.user)

    @extend_schema(request=None, responses={204: None})
    @action(detail=True, methods=["post"], filter_backends=[])
    def read(self, request, pk=None):
        alert = self.get_object()
        self.get_queryset().filter(pk=alert.pk, read_at__isnull=True).update(read_at=timezone.now())
        return Response(status=204)

    @extend_schema(request=None, responses={204: None})
    @action(detail=False, methods=["post"], filter_backends=[], url_path="read-all")
    def read_all(self, request):
        self.get_queryset().filter(read_at__isnull=True).update(read_at=timezone.now())
        return Response(status=204)

    @extend_schema(responses=UnreadCountSerializer)
    @action(
        detail=False,
        methods=["get"],
        filter_backends=[],
        pagination_class=None,
        url_path="unread-count",
    )
    def unread_count(self, request):
        return Response({"count": self.get_queryset().filter(read_at__isnull=True).count()})
