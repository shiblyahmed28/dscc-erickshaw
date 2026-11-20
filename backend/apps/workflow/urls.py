"""Workflow: counter drafts, the wizard's lookups, applications (approval engine: P3.2)."""

from django.urls import include, path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("drafts", views.DraftViewSet, basename="workflow-draft")
router.register("applications", views.ApplicationViewSet, basename="workflow-application")

urlpatterns = [
    path("wizard/zones/", views.WizardZonesView.as_view(), name="wizard-zones"),
    path("wizard/garages/", views.WizardGaragesView.as_view(), name="wizard-garages"),
    path("wizard/models/", views.WizardModelsView.as_view(), name="wizard-models"),
    path("wizard/wards/", views.WizardWardsView.as_view(), name="wizard-wards"),
    path("wizard/vehicles/", views.WizardVehiclesView.as_view(), name="wizard-vehicles"),
    path("", include(router.urls)),
]
