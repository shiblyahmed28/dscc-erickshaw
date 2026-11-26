from django.urls import include, path
from rest_framework.routers import SimpleRouter

from . import act_as_views, admin_views, profile_views, views

router = SimpleRouter()
router.register("users", admin_views.UserViewSet, basename="iam-user")
router.register("roles", admin_views.RoleViewSet, basename="iam-role")
router.register("offices", admin_views.OfficeViewSet, basename="iam-office")
router.register("organisations", admin_views.OrganisationViewSet, basename="iam-organisation")

urlpatterns = [
    path("me/", views.MeView.as_view(), name="iam-me"),
    path("act-as/citizens/", act_as_views.ActAsCitizensView.as_view(), name="iam-act-as-citizens"),
    path(
        "act-as/manufacturers/",
        act_as_views.ActAsManufacturersView.as_view(),
        name="iam-act-as-manufacturers",
    ),
    path("me/contact/code/", views.AddContactRequestView.as_view(), name="iam-contact-code"),
    path("me/contact/confirm/", views.AddContactConfirmView.as_view(), name="iam-contact-confirm"),
    path("me/preferences/", views.PreferencesView.as_view(), name="iam-me-preferences"),
    path("me/profile/", profile_views.MyProfileView.as_view(), name="iam-my-profile"),
    path("me/profile/photo/", profile_views.MyPhotoView.as_view(), name="iam-my-photo"),
    path("signatory/", profile_views.SignatoryView.as_view(), name="iam-signatory"),
    path(
        "users/<uuid:pk>/profile/",
        profile_views.UserProfileView.as_view(),
        name="iam-user-profile",
    ),
    path(
        "users/<uuid:pk>/profile/signature/",
        profile_views.UserSignatureView.as_view(),
        name="iam-user-signature",
    ),
    path(
        "users/<uuid:pk>/profile/photo/",
        profile_views.UserPhotoView.as_view(),
        name="iam-user-photo",
    ),
    path(
        "users/<uuid:pk>/postings/",
        profile_views.UserPostingsView.as_view(),
        name="iam-user-postings",
    ),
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
