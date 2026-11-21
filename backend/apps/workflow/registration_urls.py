"""Mounted at /api/v1/fleet/ before the fleet app's own routes."""

from django.urls import URLPattern, URLResolver, include, path

from .registration_views import router

urlpatterns: list[URLPattern | URLResolver] = [path("", include(router.urls))]
