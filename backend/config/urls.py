from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from jobs.views import CompanyViewSet, JobViewSet, health

router = DefaultRouter()
router.register("jobs", JobViewSet)
router.register("companies", CompanyViewSet)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", health),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/ai/", include("intelligence.urls")),
    path("api/", include("career.urls")),
    path("api/", include(router.urls)),
]
