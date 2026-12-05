"""Notifications API (mounted at /api/v1/notify/)."""

from django.urls import URLPattern, URLResolver, include, path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("templates", views.TemplateViewSet, basename="notify-template")
router.register("event-rules", views.EventRuleViewSet, basename="notify-rule")
router.register("messages", views.MessageViewSet, basename="notify-message")
router.register("sms-messages", views.SmsMessageViewSet, basename="notify-sms-message")
router.register("me", views.MeViewSet, basename="notify-me")

urlpatterns: list[URLPattern | URLResolver] = [
    path("meta/", views.MetaView.as_view(), name="notify-meta"),
    path("matrix/", views.MatrixView.as_view(), name="notify-matrix"),
    path("matrix/cell/", views.MatrixCellView.as_view(), name="notify-matrix-cell"),
    path("dev/sms-outbox/", views.DevSmsOutboxView.as_view(), name="notify-sms-outbox"),
    path("", include(router.urls)),
]
