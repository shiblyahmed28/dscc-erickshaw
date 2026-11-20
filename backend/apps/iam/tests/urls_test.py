from django.urls import include, path
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.iam.permissions import IsCitizenUser, IsStaffUser


class StaffOnly(APIView):
    permission_classes = [IsStaffUser]

    def get(self, request):
        return Response({"ok": True})


class CitizenOnly(APIView):
    permission_classes = [IsCitizenUser]

    def get(self, request):
        return Response({"ok": True})


urlpatterns = [
    path("t/staff/", StaffOnly.as_view()),
    path("t/citizen/", CitizenOnly.as_view()),
    path("", include("config.urls")),
]
