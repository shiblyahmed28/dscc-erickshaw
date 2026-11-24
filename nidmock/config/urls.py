from django.contrib import admin
from django.urls import include, path

api = [path("api/v1/", include("records.urls"))]
urlpatterns = [
    *api,  # reached directly inside the Docker network (the main system, the health check)
    path("nidmock/", include([*api, path("", admin.site.urls)])),  # through Nginx
]
