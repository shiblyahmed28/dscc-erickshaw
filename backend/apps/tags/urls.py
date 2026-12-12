"""Tags API URLs (X13.1): /api/v1/tags/"""

from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("batches", views.BatchViewSet, basename="tag-batch")
router.register("tags", views.TagViewSet, basename="tag")
router.register("events", views.EventViewSet, basename="tag-event")

urlpatterns = [
    path("options/", views.OptionsView.as_view(), name="tag-options"),
    path("verify/nfc/", views.VerifyNfcView.as_view(), name="tag-verify-nfc"),
    path("verify/uhf/", views.VerifyUhfView.as_view(), name="tag-verify-uhf"),
    *router.urls,
]
