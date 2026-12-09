from django.urls import path

from . import views

urlpatterns = [
    path("message/", views.MessageView.as_view(), name="assistant-message"),
    path("unanswered/", views.LogReportView.as_view(), name="assistant-unanswered"),
]
