"""Unauthenticated finance endpoints, mounted at /api/v1/public/."""

from django.urls import path

from . import payment_views

urlpatterns = [
    path("receipts/<str:token>/", payment_views.PublicReceiptView.as_view(), name="public-receipt"),
]
