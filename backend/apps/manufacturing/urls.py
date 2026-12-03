"""Manufacturer module API URLs (X5.1): /api/v1/manufacturing/"""

from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("speedometers", views.SpeedometerViewSet, basename="speedometer")

urlpatterns = router.urls
