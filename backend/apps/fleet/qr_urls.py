from django.urls import path

from . import qr_views

urlpatterns = [
    path("<str:token>/resolve/", qr_views.QrResolveView.as_view(), name="qr-resolve"),
]
