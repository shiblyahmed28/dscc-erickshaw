"""The mobile app's own routes (``/api/v1/mobile/``)."""

from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.HealthView.as_view(), name="mobile-health"),
    path("me/", views.MeView.as_view(), name="mobile-me"),
    path("scan/", views.ScanView.as_view(), name="mobile-scan"),
    path("offences/", views.OffencesView.as_view(), name="mobile-offences"),
    path("cases/preview/", views.CasePreviewView.as_view(), name="mobile-case-preview"),
    path("cases/", views.CasesView.as_view(), name="mobile-cases"),
    path(
        "profile/<str:kind>/<uuid:pk>/",
        views.ProfileView.as_view(),
        name="mobile-profile",
    ),
    path("files/<uuid:pk>/", views.PhotoView.as_view(), name="mobile-file"),
]
