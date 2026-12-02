"""Workflow: counter drafts, the wizard's lookups, applications (approval engine: P3.2)."""

from django.urls import include, path
from rest_framework.routers import SimpleRouter

from . import appeal_views, approval_views, licence_views, views

router = SimpleRouter()
router.register("drafts", views.DraftViewSet, basename="workflow-draft")
router.register("applications", views.ApplicationViewSet, basename="workflow-application")
router.register("approval-tasks", approval_views.ApprovalTaskViewSet, basename="approval-task")
router.register("policies", approval_views.PolicyViewSet, basename="approval-policy")
router.register("appeals", appeal_views.AppealViewSet, basename="appeal")

urlpatterns = [
    path("wizard/zones/", views.WizardZonesView.as_view(), name="wizard-zones"),
    path("wizard/garages/", views.WizardGaragesView.as_view(), name="wizard-garages"),
    path("wizard/models/", views.WizardModelsView.as_view(), name="wizard-models"),
    path("wizard/wards/", views.WizardWardsView.as_view(), name="wizard-wards"),
    path("wizard/nid-check/", views.WizardNidCheckView.as_view(), name="wizard-nid-check"),
    path("wizard/chassis/", views.WizardChassisView.as_view(), name="wizard-chassis"),
    path("wizard/vehicles/", views.WizardVehiclesView.as_view(), name="wizard-vehicles"),
    # X3.2: the generic officer review of a licence application
    path(
        "licence-applications/<uuid:pk>/",
        licence_views.LicenceApplicationReviewView.as_view(),
        name="licence-application-review",
    ),
    path("", include(router.urls)),
]
