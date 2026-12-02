"""Staff profile API (R2.1): own profile, admin profile, photo, signature, postings, signatory."""

from typing import Any, cast

from django.db.models import QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import HasPermission

from . import profile_serializers as ps
from . import scoping, signatory
from .models import User
from .services import profiles


def _users() -> QuerySet[User]:
    return User.objects.select_related("posting_office", "staff_profile").filter(user_type="STAFF")


def _fresh(pk: Any) -> User:
    return _users().get(pk=pk)


class MyProfileView(APIView):
    """``GET/PATCH /iam/me/profile/``: a staff member's own profile (self-service fields only)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses=ps.StaffProfileSerializer)
    def get(self, request: Request) -> Response:
        user = cast(User, request.user)
        profiles.profile_of(user)
        return Response(ps.StaffProfileSerializer(_fresh(user.pk)).data)

    @extend_schema(request=ps.ProfileUpdateSerializer, responses=ps.StaffProfileSerializer)
    def patch(self, request: Request) -> Response:
        user = cast(User, request.user)
        ser = ps.ProfileUpdateSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        profiles.update_profile(
            actor=user, user=user, changes=dict(ser.validated_data), request=request
        )
        return Response(ps.StaffProfileSerializer(_fresh(user.pk)).data)


class MyPhotoView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=ps.FileRefSerializer, responses=ps.StaffProfileSerializer)
    def put(self, request: Request) -> Response:
        user = cast(User, request.user)
        ser = ps.FileRefSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        profiles.set_photo(
            actor=user, user=user, file_id=ser.validated_data["file_id"], request=request
        )
        return Response(ps.StaffProfileSerializer(_fresh(user.pk)).data)


class _UserBase(APIView):
    permission_classes = [HasPermission]

    def _user(self, pk: str) -> User:
        # W1.1: another organisation's staff profile is a 404 for everyone but the super admin
        user = (
            scoping.administration_queryset(_users(), cast(User, self.request.user))
            .filter(pk=pk)
            .first()
        )
        if user is None:
            raise NotFound()
        return user


class UserProfileView(_UserBase):
    """``GET/PATCH /iam/users/{id}/profile/``."""

    permission_map = {
        "get": ("page.users", "staff.manage_profiles"),
        "patch": "staff.manage_profiles",
    }

    @extend_schema(responses=ps.StaffProfileSerializer)
    def get(self, request: Request, pk: str) -> Response:
        return Response(ps.StaffProfileSerializer(self._user(pk)).data)

    @extend_schema(request=ps.ProfileUpdateSerializer, responses=ps.StaffProfileSerializer)
    def patch(self, request: Request, pk: str) -> Response:
        user = self._user(pk)
        ser = ps.ProfileUpdateSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        profiles.update_profile(
            actor=cast(User, request.user),
            user=user,
            changes=dict(ser.validated_data),
            request=request,
        )
        return Response(ps.StaffProfileSerializer(_fresh(user.pk)).data)


class UserSignatureView(_UserBase):
    """``PUT/DELETE /iam/users/{id}/profile/signature/`` (admin only)."""

    permission_map = {"put": "staff.manage_profiles", "delete": "staff.manage_profiles"}

    @extend_schema(request=ps.FileRefSerializer, responses=ps.StaffProfileSerializer)
    def put(self, request: Request, pk: str) -> Response:
        user = self._user(pk)
        ser = ps.FileRefSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        profiles.set_signature(
            actor=cast(User, request.user),
            user=user,
            file_id=ser.validated_data["file_id"],
            request=request,
        )
        return Response(ps.StaffProfileSerializer(_fresh(user.pk)).data)

    @extend_schema(responses=ps.StaffProfileSerializer)
    def delete(self, request: Request, pk: str) -> Response:
        user = self._user(pk)
        profiles.clear_signature(actor=cast(User, request.user), user=user, request=request)
        return Response(ps.StaffProfileSerializer(_fresh(user.pk)).data)


class UserPhotoView(_UserBase):
    permission_map = {"put": "staff.manage_profiles"}

    @extend_schema(request=ps.FileRefSerializer, responses=ps.StaffProfileSerializer)
    def put(self, request: Request, pk: str) -> Response:
        user = self._user(pk)
        ser = ps.FileRefSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        profiles.set_photo(
            actor=cast(User, request.user),
            user=user,
            file_id=ser.validated_data["file_id"],
            request=request,
        )
        return Response(ps.StaffProfileSerializer(_fresh(user.pk)).data)


class UserPostingsView(_UserBase):
    """``GET/POST /iam/users/{id}/postings/``."""

    permission_map = {
        "get": ("page.users", "staff.manage_profiles"),
        "post": "staff.manage_profiles",
    }

    @extend_schema(responses=ps.PostingSerializer(many=True))
    def get(self, request: Request, pk: str) -> Response:
        rows = self._user(pk).postings.select_related("office")
        return Response(ps.PostingSerializer(rows, many=True).data)

    @extend_schema(request=ps.PostingInputSerializer, responses={201: ps.PostingSerializer})
    def post(self, request: Request, pk: str) -> Response:
        ser = ps.PostingInputSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        posting = profiles.add_posting(
            actor=cast(User, request.user),
            user=self._user(pk),
            request=request,
            **ser.validated_data,
        )
        return Response(ps.PostingSerializer(posting).data, status=status.HTTP_201_CREATED)


class SignatoryView(APIView):
    """``GET/PUT /iam/signatory/``: whose signature prints on plates, cards,
    Mushak-6.3 and licences."""

    permission_classes = [HasPermission]
    permission_map = {
        "get": ("settings.signatory_manage", "page.settings"),
        "put": "settings.signatory_manage",
    }

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response(signatory.current())

    @extend_schema(request=ps.SignatorySerializer, responses={200: dict})
    def put(self, request: Request) -> Response:
        ser = ps.SignatorySerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        return Response(
            signatory.save(
                actor=cast(User, request.user), data=dict(ser.validated_data), request=request
            )
        )
