"""Tags API URLs (X13.1): /api/v1/tags/"""

from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("batches", views.BatchViewSet, basename="tag-batch")
router.register("tags", views.TagViewSet, basename="tag")
router.register("events", views.EventViewSet, basename="tag-event")
router.register("allocations", views.AllocationViewSet, basename="tag-allocation")
router.register("replacements", views.ReplacementViewSet, basename="tag-replacement")
router.register("portal/allocations", views.PortalAllocationViewSet, basename="tag-portal")

urlpatterns = [
    path("options/", views.OptionsView.as_view(), name="tag-options"),
    path("simulator/", views.SimulatorView.as_view(), name="tag-simulator"),
    path("verify/nfc/", views.VerifyNfcView.as_view(), name="tag-verify-nfc"),
    path("verify/uhf/", views.VerifyUhfView.as_view(), name="tag-verify-uhf"),
    path(
        "vehicles/<str:pk>/chip-check/",
        views.VehicleChipCheckView.as_view(),
        name="tag-vehicle-check",
    ),
    *router.urls,
]
