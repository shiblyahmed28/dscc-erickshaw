"""Who the super admin can act as (ADR-W-025): the lists behind the two pickers."""

from typing import Any, cast

from django.db.models import Q
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from . import selectors
from .contact import has_real_email
from .enums import UserType
from .models import User

MAX_ROWS = 20


def _super_admin(request: Request) -> User:
    user = cast(User, request.user)
    if user.user_type != UserType.STAFF or not selectors.is_super_admin(user):
        raise PermissionDenied()
    return user


class ActAsCitizensView(APIView):
    """``GET /iam/act-as/citizens/?q=``: citizen accounts by name, email or mobile (at most 20)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(parameters=[OpenApiParameter("q", str, required=False)], responses={200: dict})
    def get(self, request: Request) -> Response:
        _super_admin(request)
        q = str(request.query_params.get("q", "")).strip()
        qs = User.objects.filter(user_type=UserType.CITIZEN, is_active=True).select_related(
            "person"
        )
        if q:
            qs = qs.filter(
                Q(email__icontains=q)
                | Q(phone__icontains=q)
                | Q(full_name_en__icontains=q)
                | Q(full_name_bn__icontains=q)
                | Q(person__name_en__icontains=q)
                | Q(person__name_bn__icontains=q)
            )
        rows: list[dict[str, Any]] = [
            {
                "id": str(u.pk),
                "name_bn": u.full_name_bn or (u.person.name_bn if u.person else ""),
                "name_en": u.full_name_en or (u.person.name_en if u.person else ""),
                # an account made with a mobile only has a made-up address: show the mobile
                "contact": u.email if has_real_email(u.email) else u.phone,
                "has_profile": u.person_id is not None,
            }
            for u in qs.order_by("-created_at")[:MAX_ROWS]
        ]
        return Response(rows)


class ActAsManufacturersView(APIView):
    """``GET /iam/act-as/manufacturers/``: the active manufacturers."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        _super_admin(request)
        from apps.fleet.models import Manufacturer

        rows = [
            {"id": str(m.pk), "code": m.code, "name_bn": m.name_bn, "name_en": m.name_en}
            for m in Manufacturer.objects.filter(is_active=True).order_by("name_en")
        ]
        return Response(rows)
