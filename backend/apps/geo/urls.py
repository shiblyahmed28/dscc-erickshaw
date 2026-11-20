from django.urls import include, path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("op-zones", views.OpZoneViewSet, basename="geo-op-zone")
router.register("admin-zones", views.AdminZoneViewSet, basename="geo-admin-zone")
router.register("wards", views.WardViewSet, basename="geo-ward")
router.register("routes", views.RouteViewSet, basename="geo-route")
router.register("restricted-roads", views.RestrictedRoadViewSet, basename="geo-restricted-road")
router.register("slow-areas", views.SlowAreaViewSet, basename="geo-slow-area")

urlpatterns = [path("", include(router.urls))]
