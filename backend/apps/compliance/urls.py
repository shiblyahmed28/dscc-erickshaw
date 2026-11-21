"""Compliance: checklists, inspections, fitness certificates."""

from django.urls import URLPattern, URLResolver, include, path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("checklists", views.ChecklistViewSet, basename="compliance-checklist")
router.register("inspections", views.InspectionViewSet, basename="compliance-inspection")
router.register("certificates", views.CertificateViewSet, basename="compliance-certificate")

urlpatterns: list[URLPattern | URLResolver] = [path("", include(router.urls))]
