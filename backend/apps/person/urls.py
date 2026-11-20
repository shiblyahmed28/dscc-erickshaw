"""Person registry: persons (NID protected), owner and driver profiles, documents, training."""

from django.urls import include, path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("persons", views.PersonViewSet, basename="person")
router.register("owners", views.OwnerViewSet, basename="person-owner")
router.register("drivers", views.DriverViewSet, basename="person-driver")

urlpatterns = [path("", include(router.urls))]
