"""Driving licence module API URLs (X6.1): /api/v1/driving/."""

from django.urls import path

from . import views

urlpatterns = [
    # what the form offers (the settings, read at use time)
    path(
        "options/",
        views.DrivingFormOptionsView.as_view(),
        name="driving-options",
    ),
    # the same options, for the citizen who fills the form
    path(
        "citizen/options/",
        views.CitizenDrivingOptionsView.as_view(),
        name="driving-citizen-options",
    ),
    # the counter entry (X6.1): a data entry operator registers the applicant and the form
    path(
        "counter/applications/",
        views.CounterApplicationView.as_view(),
        name="driving-counter-application",
    ),
    path(
        "counter/applications/<uuid:pk>/documents/",
        views.CounterDocumentView.as_view(),
        name="driving-counter-documents",
    ),
    path(
        "counter/applications/<uuid:pk>/submit/",
        views.CounterSubmitView.as_view(),
        name="driving-counter-submit",
    ),
    # what the licence verification officer reads
    path(
        "verification/<uuid:pk>/",
        views.VerificationView.as_view(),
        name="driving-verification",
    ),
    # the learner permit of an issued application
    path(
        "applications/<uuid:pk>/permit/",
        views.LearnerPermitView.as_view(),
        name="driving-learner-permit",
    ),
]
