"""Unauthenticated finance endpoints, mounted at /api/v1/public/."""

from django.urls import path

from . import payment_views

urlpatterns = [
    path("app/paid/", payment_views.AppPaidView.as_view(), name="public-app-paid"),
    path("receipts/<str:token>/", payment_views.PublicReceiptView.as_view(), name="public-receipt"),
]
