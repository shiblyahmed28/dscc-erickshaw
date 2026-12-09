"""The mobile app's own routes (``/api/v1/mobile/``)."""

from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.HealthView.as_view(), name="mobile-health"),
    path("me/", views.MeView.as_view(), name="mobile-me"),
]
