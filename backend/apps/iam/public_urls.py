"""Unauthenticated endpoints, mounted at /api/v1/public/ (docs/API.md)."""

from django.urls import path

from . import views

urlpatterns = [
    path("citizen/code/", views.CitizenCodeView.as_view(), name="citizen-code"),
    path("citizen/signup/", views.CitizenSignupView.as_view(), name="citizen-signup"),
    path(
        "citizen/password-reset/",
        views.CitizenPasswordResetView.as_view(),
        name="citizen-password-reset",
    ),
    path("citizen/set-password/", views.SetPasswordLinkView.as_view(), name="citizen-set-password"),
]
