from django.urls import path

from . import views

urlpatterns = [
    path("status/", views.StatusView.as_view()),
    path("jobs/<int:job_id>/", views.JobInsightView.as_view()),
    path("analyses/", views.AnalysisListView.as_view()),
    path("analyses/<uuid:pk>/", views.AnalysisDetailView.as_view()),
    path("usage/", views.UsageView.as_view()),
]
