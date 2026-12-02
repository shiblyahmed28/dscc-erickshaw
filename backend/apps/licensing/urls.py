"""Licensing API URLs (X3.1): /api/v1/licensing/"""

from django.urls import path

from . import views

urlpatterns = [
    path("licences/", views.LicenceViewSet.as_view({"get": "list"}), name="licences"),
    path(
        "licences/<uuid:pk>/",
        views.LicenceViewSet.as_view({"get": "retrieve"}),
        name="licence-detail",
    ),
    path(
        "licences/<uuid:pk>/pdf/",
        views.LicenceViewSet.as_view({"get": "pdf"}),
        name="licence-pdf",
    ),
    *(
        path(
            f"licences/<uuid:pk>/{name}/",
            views.LicenceViewSet.as_view({"post": name}),
            name=f"licence-{name}",
        )
        for name in views.ACTIONS
    ),
]
