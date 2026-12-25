"""Licensing API (X3.1): ``/api/v1/licensing/`` for staff, ``/api/v1/citizen/licences/`` for
citizens.

Staff: the list and profile need ``page.licences`` (scoped, ``selectors.staff_licences``); the
actions need their own permission and are scoped by it; an out-of-scope licence is a 404. Citizens
see only the licences they hold; anything else is the same neutral 404.
"""

import uuid
from typing import Any, cast

from drf_spectacular.utils import extend_schema
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core import audit, storage
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.models import File
from apps.core.permissions import HasPermission, IsCitizenUser
from apps.iam.models import User

from . import pdf_service, selectors, services
from .models import Licence
from .serializers import (
    CitizenLicenceSerializer,
    FileLinkSerializer,
    LicenceDetailSerializer,
    LicenceListSerializer,
    ReasonInput,
)

ACTIONS = {
    "suspend": ("licence.suspend", services.suspend),
    "reinstate": ("licence.reinstate", services.reinstate),
    "cancel": ("licence.cancel", services.cancel),
}


def pdf_file(request: Request, licence: Licence) -> File:
    """The licence PDF (made now when it does not exist yet); handing it out is audited."""
    file = licence.pdf_file
    if file is None:
        file = pdf_service.make_pdf(licence_id=licence.pk, actor=request.user)
    if file is None:
        raise NotFound()
    audit.record(
        actor=request.user,
        action=AuditAction.EXPORT,
        entity="licensing.licence",
        entity_id=licence.pk,
        after={"document": "licence_pdf", "licence_no": licence.licence_no},
        request=request,
    )
    return file


def pdf_link(request: Request, licence: Licence) -> Response:
    """A 5-minute link to the licence PDF."""
    file = pdf_file(request, licence)
    url, expires = storage.presign_get(file.object_key, file.original_name)
    return Response({"url": url, "expires_at": expires.isoformat()})


class LicenceViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [HasPermission]
    permission_map = {
        "list": selectors.PAGE,
        "retrieve": (selectors.PAGE, selectors.FILE_CASE),
        "pdf": selectors.PAGE,
        **{name: code for name, (code, _) in ACTIONS.items()},
    }

    def get_serializer_class(self) -> Any:
        return LicenceListSerializer if self.action == "list" else LicenceDetailSerializer

    def get_queryset(self) -> Any:
        if self.action == "retrieve":  # X4.1: a case officer opens a driving licence
            return selectors.readable_licences(self.request.user).prefetch_related("events__actor")
        code = self.permission_map.get(str(self.action), selectors.PAGE)
        return selectors.staff_licences(self.request.user, str(code))

    def list(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        ward = (request.query_params.get("ward") or "").strip()
        if ward:
            try:
                uuid.UUID(ward)
            except ValueError:
                raise BusinessRuleError(
                    "VALIDATION", "ওয়ার্ড সঠিক নয়।", "The ward is not valid.", status=400
                ) from None
        qs = selectors.filter_licences(self.get_queryset(), request.query_params)
        page = self.paginate_queryset(qs.order_by("-issued_at"))
        ser = LicenceListSerializer(page, many=True, context={"request": request})
        return self.get_paginated_response(ser.data)

    @extend_schema(responses={200: FileLinkSerializer})
    @action(detail=True, methods=["get"], url_path="pdf")
    def pdf(self, request: Request, pk: Any = None) -> Response:
        return pdf_link(request, self.get_object())

    def _act(self, request: Request, name: str) -> Response:
        licence = self.get_object()
        ser = ReasonInput(data=request.data)
        ser.is_valid(raise_exception=True)
        _, fn = ACTIONS[name]
        fn(
            actor=request.user,
            licence=licence,
            reason=ser.validated_data["reason"],
            request=request,
        )
        fresh = self.get_queryset().prefetch_related("events__actor").get(pk=licence.pk)
        return Response(LicenceDetailSerializer(fresh, context={"request": request}).data)

    @extend_schema(request=ReasonInput, responses={200: LicenceDetailSerializer})
    @action(detail=True, methods=["post"], url_path="suspend")
    def suspend(self, request: Request, pk: Any = None) -> Response:
        return self._act(request, "suspend")

    @extend_schema(request=ReasonInput, responses={200: LicenceDetailSerializer})
    @action(detail=True, methods=["post"], url_path="reinstate")
    def reinstate(self, request: Request, pk: Any = None) -> Response:
        return self._act(request, "reinstate")

    @extend_schema(request=ReasonInput, responses={200: LicenceDetailSerializer})
    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request: Request, pk: Any = None) -> Response:
        return self._act(request, "cancel")


# ------------------------------------------------------------------ citizen ("আমার লাইসেন্স")


def own(request: Request, pk: str) -> Licence:
    try:
        uuid.UUID(str(pk))
    except ValueError:
        raise NotFound() from None
    licence = selectors.citizen_licences(cast(User, request.user)).filter(pk=pk).first()
    if licence is None:
        raise NotFound()
    return licence


class CitizenLicencesView(APIView):
    """``GET /citizen/licences/``: the licences the signed-in citizen holds."""

    permission_classes = [IsCitizenUser]

    @extend_schema(responses={200: CitizenLicenceSerializer(many=True)})
    def get(self, request: Request) -> Response:
        rows = selectors.citizen_licences(cast(User, request.user)).order_by("-issued_at")
        return Response(CitizenLicenceSerializer(rows, many=True).data)


class CitizenLicencePdfView(APIView):
    """``GET /citizen/licences/{id}/pdf/``: a 5-minute link to the citizen's own licence PDF;
    another licence is the same neutral 404 as one that does not exist."""

    permission_classes = [IsCitizenUser]

    @extend_schema(responses={200: FileLinkSerializer})
    def get(self, request: Request, pk: str) -> Response:
        return pdf_link(request, own(request, pk))
