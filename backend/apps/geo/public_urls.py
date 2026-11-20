"""Unauthenticated geography endpoints, mounted at /api/v1/public/ (docs/API.md)."""

from django.urls import path

from . import views

urlpatterns = [path("zones/", views.PublicZonesView.as_view(), name="public-zones")]
