"""Unauthenticated endpoints, mounted at /api/v1/public/ (docs/API.md)."""

from django.urls import path

from . import views

urlpatterns = [
    path("citizen-signup/", views.CitizenSignupView.as_view(), name="citizen-signup"),
]
