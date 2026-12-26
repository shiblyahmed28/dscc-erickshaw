"""Unauthenticated routes, mounted at /api/v1/public/ (RD1.1)."""

from django.urls import path

from . import views

urlpatterns = [
    path("ride/places/", views.PublicFareBoxView.as_view(), name="public-ride-places"),
    path("ride/fare/", views.PublicFareView.as_view(), name="public-ride-fare"),
]
