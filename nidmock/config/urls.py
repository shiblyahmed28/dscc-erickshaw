from django.contrib import admin
from django.contrib.auth.views import LogoutView
from django.urls import include, path

from records import portal

urlpatterns = [
    # reached inside the Docker network by the main system and the health check
    path("api/v1/", include("records.urls")),
    path("api/v1/hub/", include("hub.urls")),  # X2.6: the mock national NID hub
    # X10.2: the portal at "/" with its own sign-in page; the Django admin stays at /admin/
    path("login/", portal.PortalLogin.as_view(), name="login"),
    path("logout/", LogoutView.as_view(next_page="login"), name="logout"),
    path("admin/", admin.site.urls),
    path("", include(portal.urlpatterns)),
]
