from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import alert_views, auth_views, views

router = DefaultRouter()
router.register("applications", views.ApplicationViewSet, basename="application")
router.register("searches", alert_views.SavedSearchViewSet, basename="saved-search")
router.register("alerts", alert_views.CareerAlertViewSet, basename="career-alert")

urlpatterns = [
    path("account/session/", auth_views.SessionView.as_view()),
    path("account/register/", auth_views.SignupView.as_view()),
    path("account/login/", auth_views.LoginView.as_view()),
    path("account/logout/", auth_views.LogoutView.as_view()),
    path("account/password/change/", auth_views.PasswordChangeView.as_view()),
    path("account/password/reset/", auth_views.PasswordResetRequestView.as_view()),
    path("account/password/reset/confirm/", auth_views.PasswordResetConfirmView.as_view()),
    path("account/delete/", auth_views.DeleteAccountView.as_view()),
    path("career/profile/", views.ProfileView.as_view()),
    path("career/resumes/", views.ResumeListView.as_view()),
    path("career/resumes/<uuid:pk>/", views.ResumeDetailView.as_view()),
    path("career/resumes/<uuid:pk>/download/", views.ResumeDownloadView.as_view()),
    path("career/saved/", views.SavedJobsView.as_view()),
    path("career/saved/import/", views.SavedImportView.as_view()),
    path("career/saved/<int:job_id>/", views.SavedJobDetailView.as_view()),
    path("career/recommendations/", views.RecommendationView.as_view()),
    path("career/", include(router.urls)),
]
