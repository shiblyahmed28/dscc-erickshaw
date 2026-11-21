"""Unauthenticated compliance endpoints, mounted at /api/v1/public/."""

from django.urls import path

from . import public_views

urlpatterns = [
    path("verify/<str:token>/", public_views.VerifyView.as_view(), name="public-verify"),
    path("qr-public-key/", public_views.QrPublicKeyView.as_view(), name="public-qr-key"),
]
