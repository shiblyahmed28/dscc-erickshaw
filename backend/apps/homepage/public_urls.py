"""Unauthenticated routes, mounted at /api/v1/public/ (X10.8)."""

from django.urls import path

from . import views

urlpatterns = [
    path("homepage/", views.PublicHomepageView.as_view(), name="public-homepage"),
    path(
        "homepage/media/<str:media_id>/", views.PublicMediaView.as_view(), name="public-home-media"
    ),
    path("application-status/", views.PublicStatusView.as_view(), name="public-app-status"),
]
