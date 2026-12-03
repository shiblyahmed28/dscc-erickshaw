"""Licensing API URLs (X3.1): /api/v1/licensing/"""

from django.urls import path

from . import appointment_views, checklist_views, committee_views, views

urlpatterns = [
    path("licences/", views.LicenceViewSet.as_view({"get": "list"}), name="licences"),
    path(
        "licences/<uuid:pk>/",
        views.LicenceViewSet.as_view({"get": "retrieve"}),
        name="licence-detail",
    ),
    path(
        "licences/<uuid:pk>/pdf/",
        views.LicenceViewSet.as_view({"get": "pdf"}),
        name="licence-pdf",
    ),
    *(
        path(
            f"licences/<uuid:pk>/{name}/",
            views.LicenceViewSet.as_view({"post": name}),
            name=f"licence-{name}",
        )
        for name in views.ACTIONS
    ),
    # X3.3: appointments
    path(
        "appointment-places/",
        appointment_views.PlaceViewSet.as_view({"get": "list", "post": "create"}),
        name="appointment-places",
    ),
    path(
        "appointment-places/<uuid:pk>/",
        appointment_views.PlaceViewSet.as_view({"patch": "partial_update"}),
        name="appointment-place",
    ),
    path(
        "appointment-slots/",
        appointment_views.SlotViewSet.as_view({"get": "list"}),
        name="appointment-slots",
    ),
    path(
        "appointment-slots/bulk/",
        appointment_views.SlotViewSet.as_view({"post": "bulk"}),
        name="appointment-slots-bulk",
    ),
    path(
        "appointment-slots/<uuid:pk>/close/",
        appointment_views.SlotViewSet.as_view({"post": "close"}),
        name="appointment-slot-close",
    ),
    path(
        "appointment-slots/<uuid:pk>/reopen/",
        appointment_views.SlotViewSet.as_view({"post": "reopen"}),
        name="appointment-slot-reopen",
    ),
    path(
        "appointments/",
        appointment_views.AppointmentViewSet.as_view({"get": "list", "post": "create"}),
        name="appointments",
    ),
    path(
        "appointments/<uuid:pk>/",
        appointment_views.AppointmentViewSet.as_view({"get": "retrieve"}),
        name="appointment-detail",
    ),
    *(
        path(
            f"appointments/<uuid:pk>/{name}/",
            appointment_views.AppointmentViewSet.as_view({"post": name}),
            name=f"appointment-{name}",
        )
        for name in ("reschedule", "cancel", "outcome")
    ),
    path(
        "appointment-officers/",
        appointment_views.OfficerOptionsView.as_view(),
        name="appointment-officers",
    ),
    path(
        "applications/<uuid:pk>/options/",
        appointment_views.ApplicationOptionsView.as_view(),
        name="licensing-application-options",
    ),
    # X3.3: scored checklists
    path(
        "checklist-templates/",
        checklist_views.TemplateViewSet.as_view({"get": "list", "post": "create"}),
        name="checklist-templates",
    ),
    path(
        "checklist-templates/<uuid:pk>/",
        checklist_views.TemplateViewSet.as_view({"get": "retrieve"}),
        name="checklist-template",
    ),
    path(
        "checklist-runs/",
        checklist_views.RunViewSet.as_view({"get": "list", "post": "create"}),
        name="checklist-runs",
    ),
    path(
        "checklist-runs/<uuid:pk>/",
        checklist_views.RunViewSet.as_view({"get": "retrieve"}),
        name="checklist-run",
    ),
    path(
        "checklist-runs/<uuid:pk>/answers/",
        checklist_views.RunViewSet.as_view({"put": "answers"}),
        name="checklist-run-answers",
    ),
    path(
        "checklist-runs/<uuid:pk>/sign/",
        checklist_views.RunViewSet.as_view({"post": "sign"}),
        name="checklist-run-sign",
    ),
    path(
        "checklist-runs/<uuid:pk>/pdf/",
        checklist_views.RunViewSet.as_view({"get": "pdf"}),
        name="checklist-run-pdf",
    ),
    # X3.4: committees
    path(
        "committees/",
        committee_views.CommitteeViewSet.as_view({"get": "list", "post": "create"}),
        name="committees",
    ),
    path(
        "committees/<uuid:pk>/",
        committee_views.CommitteeViewSet.as_view({"patch": "partial_update"}),
        name="committee",
    ),
    path(
        "committees/<uuid:pk>/members/",
        committee_views.CommitteeViewSet.as_view({"post": "members"}),
        name="committee-members",
    ),
    path(
        "committees/<uuid:pk>/members/<uuid:seat>/end/",
        committee_views.CommitteeViewSet.as_view({"post": "end"}),
        name="committee-member-end",
    ),
    path(
        "committee-candidates/",
        committee_views.CommitteeCandidatesView.as_view(),
        name="committee-candidates",
    ),
    path(
        "committee-rounds/",
        committee_views.CommitteeRoundViewSet.as_view({"get": "list"}),
        name="committee-rounds",
    ),
    path(
        "committee-rounds/<uuid:pk>/",
        committee_views.CommitteeRoundViewSet.as_view({"get": "retrieve"}),
        name="committee-round",
    ),
    path(
        "committee-rounds/<uuid:pk>/minutes/",
        committee_views.CommitteeRoundViewSet.as_view({"get": "minutes"}),
        name="committee-round-minutes",
    ),
    path(
        "committee-rounds/<uuid:pk>/visit-outcome/",
        committee_views.CommitteeRoundViewSet.as_view({"post": "visit_outcome"}),
        name="committee-round-visit-outcome",
    ),
    *(
        path(
            f"committee-rounds/<uuid:pk>/{name}/",
            committee_views.CommitteeRoundViewSet.as_view({"post": name}),
            name=f"committee-round-{name}",
        )
        for name in ("vote", "decide", "visit", "attachments", "close")
    ),
]
