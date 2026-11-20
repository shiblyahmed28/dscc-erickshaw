from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("zone-things", views.ZoneThingViewSet, basename="zone-thing")
router.register("full-things", views.FullThingViewSet, basename="full-thing")
router.register("office-things", views.OfficeOnlyThingViewSet, basename="office-thing")
router.register("unmapped-things", views.UnmappedThingViewSet, basename="unmapped-thing")

urlpatterns = [path("api/v1/", include(router.urls))]
