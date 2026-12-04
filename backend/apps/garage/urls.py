"""Garage and charging point licence module API URLs (X7.1): /api/v1/garage/."""

from django.urls import path

from . import views

urlpatterns = [
    # what the form offers (the settings, read at use time)
    path(
        "options/",
        views.GarageFormOptionsView.as_view(),
        name="garage-options",
    ),
    # the same options, for the citizen who fills the form
    path(
        "citizen/options/",
        views.CitizenGarageOptionsView.as_view(),
        name="garage-citizen-options",
    ),
    # the counter entry (X7.1): a data entry operator registers the applicant, and — after the
    # application fee is paid — fills the form, attaches the papers and submits
    path(
        "counter/applications/",
        views.CounterApplicationView.as_view(),
        name="garage-counter-application",
    ),
    path(
        "counter/applications/<uuid:pk>/form/",
        views.CounterFormView.as_view(),
        name="garage-counter-form",
    ),
    path(
        "counter/applications/<uuid:pk>/documents/",
        views.CounterDocumentView.as_view(),
        name="garage-counter-documents",
    ),
    path(
        "counter/applications/<uuid:pk>/submit/",
        views.CounterSubmitView.as_view(),
        name="garage-counter-submit",
    ),
    # what the licence verification officer reads
    path(
        "verification/<uuid:pk>/",
        views.VerificationView.as_view(),
        name="garage-verification",
    ),
    # X7.2: the garage inspector's list — the applications waiting for the site visit
    path(
        "site-visit/applications/",
        views.SiteVisitListView.as_view(),
        name="garage-site-visit-list",
    ),
]
