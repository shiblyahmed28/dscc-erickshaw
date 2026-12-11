from django.urls import path

from . import views

urlpatterns = [
    path("citizen/message/", views.CitizenMessageView.as_view(), name="assistant-citizen"),
    path("officer/message/", views.OfficerMessageView.as_view(), name="assistant-officer"),
    path("unanswered/", views.LogReportView.as_view(), name="assistant-unanswered"),
]
