from typing import Any, cast

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .models import User
from .serializers import (
    AddContactConfirmSerializer,
    AddContactRequestSerializer,
    CitizenCodeRequestSerializer,
    CitizenCodeRulesSerializer,
    CitizenPasswordResetSerializer,
    CitizenSignupSerializer,
    MeSerializer,
    MeWithStyleSerializer,
    PreferencesSerializer,
    SavedPreferencesSerializer,
    SetPasswordLinkSerializer,
)
from .services import citizen_accounts
from .throttles import SignupIPThrottle


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=MeSerializer)
    def get(self, request: Request) -> Response:
        return Response(MeSerializer(cast(User, request.user)).data)


class PreferencesView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=SavedPreferencesSerializer)
    def get(self, request: Request) -> Response:
        return Response(SavedPreferencesSerializer(cast(User, request.user)).data)

    @extend_schema(request=PreferencesSerializer, responses=MeWithStyleSerializer)
    def patch(self, request: Request) -> Response:
        serializer = PreferencesSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = services.update_preferences(
            user=cast(User, request.user),
            language=serializer.validated_data.get("preferred_language"),
            theme=serializer.validated_data.get("preferred_theme"),
            ui_style=serializer.validated_data.get("ui_style"),
        )
        return Response(MeWithStyleSerializer(user).data)


def _ip(request: Request) -> str | None:
    from apps.core.audit import client_ip

    return client_ip(request.META)


def _login_of(user: User) -> str:
    """What the citizen types at the sign-in page: the mobile as 01XXXXXXXXX, or the email."""
    from .contact import has_real_email, local_mobile

    if user.phone and not has_real_email(user.email):
        return local_mobile(user.phone)
    return user.email if has_real_email(user.email) else local_mobile(user.phone)


def _sign_in_as(user: User) -> dict[str, str]:
    """What the page needs to sign this person in: the login to fill in, and the account's id at
    Keycloak, so a browser that still holds somebody else's session is noticed."""
    return {"login": _login_of(user), "account": str(user.keycloak_sub or "")}


class _Public(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list[Any] = []
    throttle_classes = [SignupIPThrottle]


class CitizenCodeView(_Public):
    """``POST /public/citizen/code/``: send a sign-up or reset code to a mobile number or email.
    Always 202 with the contact as typed, whether or not an account exists.
    ``GET``: the rules of a code and of a password, the same for everybody (M3.1, for the app)."""

    def get_throttles(self) -> list[Any]:
        if self.request.method == "GET":  # reading the rules does not use up the code requests
            return [throttle() for throttle in APIView.throttle_classes]
        return super().get_throttles()

    @extend_schema(responses=CitizenCodeRulesSerializer)
    def get(self, request: Request) -> Response:
        rules: Any = citizen_accounts.code_rules()
        return Response(CitizenCodeRulesSerializer(instance=rules).data)

    @extend_schema(request=CitizenCodeRequestSerializer, responses={202: dict})
    def post(self, request: Request) -> Response:
        body = CitizenCodeRequestSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        hint = citizen_accounts.request_code(
            purpose=data["purpose"],
            raw_contact=data["contact"],
            ip=_ip(request),
            lang=data["lang"],
            channel=data.get("channel"),
        )
        return Response({"contact_hint": hint}, status=status.HTTP_202_ACCEPTED)


class CitizenSignupView(_Public):
    """``POST /public/citizen/signup/``: code + password + name → the account is made."""

    @extend_schema(request=CitizenSignupSerializer, responses={201: dict})
    def post(self, request: Request) -> Response:
        body = CitizenSignupSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        user = citizen_accounts.complete_signup(
            raw_contact=data["contact"],
            code=data["code"],
            password=data["password"],
            full_name_bn=data["full_name_bn"],
            full_name_en=data["full_name_en"],
            request=request,
            channel=data.get("channel"),
        )
        return Response(_sign_in_as(user), status=status.HTTP_201_CREATED)


class CitizenPasswordResetView(_Public):
    @extend_schema(request=CitizenPasswordResetSerializer, responses={200: dict})
    def post(self, request: Request) -> Response:
        body = CitizenPasswordResetSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        user = citizen_accounts.reset_password(
            raw_contact=body.validated_data["contact"],
            code=body.validated_data["code"],
            password=body.validated_data["password"],
            request=request,
            channel=body.validated_data.get("channel"),
        )
        return Response({"ok": True, **_sign_in_as(user)})


class SetPasswordLinkView(_Public):
    """``POST /public/citizen/set-password/``: the one-time link of a counter-made account."""

    @extend_schema(request=SetPasswordLinkSerializer, responses={200: dict})
    def post(self, request: Request) -> Response:
        body = SetPasswordLinkSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        user = citizen_accounts.set_password_with_link(
            token=body.validated_data["token"],
            password=body.validated_data["password"],
            request=request,
        )
        return Response({"ok": True, **_sign_in_as(user)})


class _CitizenOnly(APIView):
    permission_classes = [IsAuthenticated]

    def _citizen(self, request: Request) -> User:
        user = cast(User, request.user)
        if user.user_type != "CITIZEN":
            raise PermissionDenied()
        return user


class AddContactRequestView(_CitizenOnly):
    """``POST /iam/me/contact/code/``: a code to the second contact (email or mobile)."""

    throttle_classes = [SignupIPThrottle]

    @extend_schema(request=AddContactRequestSerializer, responses={202: dict})
    def post(self, request: Request) -> Response:
        body = AddContactRequestSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        hint = citizen_accounts.request_add_contact(
            user=self._citizen(request),
            raw_contact=body.validated_data["contact"],
            ip=_ip(request),
            lang=body.validated_data["lang"],
        )
        return Response({"contact_hint": hint}, status=status.HTTP_202_ACCEPTED)


class AddContactConfirmView(_CitizenOnly):
    @extend_schema(request=AddContactConfirmSerializer, responses={200: MeSerializer})
    def post(self, request: Request) -> Response:
        body = AddContactConfirmSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        user = citizen_accounts.confirm_add_contact(
            user=self._citizen(request),
            raw_contact=body.validated_data["contact"],
            code=body.validated_data["code"],
            request=request,
        )
        return Response(MeSerializer(user).data)
