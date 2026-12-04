"""Driving licence module API URLs (X6.1, X6.2): /api/v1/driving/."""

from django.urls import path

from . import exam_views, views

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
    # ---- X6.2: the driving exam (the examiner)
    path(
        "exam/applications/",
        exam_views.ExamListView.as_view(),
        name="driving-exam-list",
    ),
    path(
        "exam/applications/<uuid:pk>/",
        exam_views.ExamSummaryView.as_view(),
        name="driving-exam-summary",
    ),
    path(
        "exam/applications/<uuid:pk>/book/",
        exam_views.ExamBookView.as_view(),
        name="driving-exam-book",
    ),
    path(
        "exam/applications/<uuid:pk>/cancel/",
        exam_views.ExamCancelView.as_view(),
        name="driving-exam-cancel",
    ),
    path(
        "exam/applications/<uuid:pk>/attempt/",
        exam_views.ExamAttemptView.as_view(),
        name="driving-exam-attempt",
    ),
    path(
        "exam/applications/<uuid:pk>/absence/",
        exam_views.ExamAbsenceView.as_view(),
        name="driving-exam-absence",
    ),
]
