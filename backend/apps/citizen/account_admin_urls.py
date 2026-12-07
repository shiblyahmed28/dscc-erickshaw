"""``/api/v1/iam/citizen-accounts/`` (X9.3). Mounted by ``config/api_router.py`` ahead of the
``iam`` routes; the code lives in the ``citizen`` app because it reads and changes the person,
the applications, the money and the cases linked to an account (``iam`` imports none of them)."""

from rest_framework.routers import SimpleRouter

from . import account_admin_views

router = SimpleRouter()
router.register("", account_admin_views.CitizenAccountViewSet, basename="citizen-account-admin")

urlpatterns = router.urls
