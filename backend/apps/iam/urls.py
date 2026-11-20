from django.urls import include, path
from rest_framework.routers import SimpleRouter

from . import admin_views, views

router = SimpleRouter()
router.register("users", admin_views.UserViewSet, basename="iam-user")
router.register("roles", admin_views.RoleViewSet, basename="iam-role")
router.register("offices", admin_views.OfficeViewSet, basename="iam-office")

urlpatterns = [
    path("me/", views.MeView.as_view(), name="iam-me"),
    path("me/preferences/", views.PreferencesView.as_view(), name="iam-me-preferences"),
    path("users/<uuid:pk>/roles/", admin_views.UserRolesView.as_view(), name="iam-user-roles"),
    path(
        "users/<uuid:pk>/roles/<uuid:assignment_id>/",
        admin_views.UserRoleDetailView.as_view(),
        name="iam-user-role",
    ),
    path(
        "roles/<uuid:pk>/permissions/",
        admin_views.RolePermissionsView.as_view(),
        name="iam-role-permissions",
    ),
    path("permissions/", admin_views.PermissionListView.as_view(), name="iam-permissions"),
    path("login-events/", admin_views.LoginEventListView.as_view(), name="iam-login-events"),
    path("", include(router.urls)),
]
