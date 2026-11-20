"""Citizen-facing API views (thin; reuse services)."""

from django.urls import URLPattern, URLResolver

urlpatterns: list[URLPattern | URLResolver] = []
