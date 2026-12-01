from django.contrib import admin
from django.urls import include, path

from records import portal

api = [
    path("api/v1/", include("records.urls")),
    path("api/v1/hub/", include("hub.urls")),  # X2.6: the mock national NID hub
]
urlpatterns = [
    *api,  # reached directly inside the Docker network (the main system, the health check)
    path(
        "nidmock/",
        include(
            [
                *api,
                # X2.6: the portal at /nidmock/, the admin at /nidmock/admin/; the login stays
                # the admin login at /nidmock/login/
                path("login/", admin.site.login, name="login"),
                path("logout/", admin.site.logout, name="logout"),
                path("admin/", admin.site.urls),
                path("", include(portal.urlpatterns)),
            ]
        ),
    ),
]
