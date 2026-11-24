from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("api/v1/", include("records.urls")),
    path("", admin.site.urls),
]
