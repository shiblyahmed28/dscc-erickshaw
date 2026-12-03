"""The manufacturer portal's applications (X5.3, ``/api/v1/manufacturing/portal/…``): the company
licence and its models with their quota, and the renewal, new-model and larger-quota applications.

Every endpoint works for the one manufacturer of the signed-in user (``fleet.portal_views``);
another company's application is simply not found. Reading needs ``page.manufacturer``; starting,
filling, paying and submitting need ``manufacturer.apply``.
"""

from typing import Any, cast

from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers as s
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core import links
from apps.core.permissions import HasPermission
from apps.finance import channels
from apps.finance.payment_serializers import PayRequestSerializer
from apps.fleet.enums import ModelStatus
from apps.fleet.models import ApprovedModel, Manufacturer
from apps.fleet.portal_views import maker_of
from apps.iam.models import User
from apps.licensing import selectors as licensing_selectors
from apps.workflow import licence_apps
from apps.workflow.enums import LICENCE_OPEN_STATES, ApplicationType
from apps.workflow.licence_views import (
    LicenceAppDocumentsInput,
    LicenceAppFormInput,
    LicenceApplicationSerializer,
    LicenceAppReasonInput,
    common_payload,
)
from apps.workflow.models import Application

from . import company_apps, views
from .serializers import ManufacturerFormOptionsSerializer

PAGE = "page.manufacturer"
APPLY = "manufacturer.apply"


class PortalStartInput(s.Serializer[None]):
    kind = s.ChoiceField(choices=list(company_apps.KINDS))
    model_licence = s.UUIDField(required=False, allow_null=True)


class PortalCompanyLicence(s.Serializer[None]):
    id = s.UUIDField()
    licence_no = s.CharField()
    status = s.CharField()
    valid_until = s.DateField(allow_null=True)
    days_left = s.IntegerField(allow_null=True)
    valid = s.BooleanField()


class PortalModelLicence(s.Serializer[None]):
    id = s.UUIDField()
    licence_no = s.CharField()
    status = s.CharField()
    quota_total = s.IntegerField()
    quota_used = s.IntegerField()
    remaining = s.IntegerField()
    can_increase = s.BooleanField()


class PortalModelRow(s.Serializer[None]):
    id = s.UUIDField()
    model_name = s.CharField()
    seats = s.IntegerField()
    licence = PortalModelLicence(allow_null=True)
    open_application = s.UUIDField(allow_null=True)


class PortalApplicationRow(s.Serializer[None]):
    id = s.UUIDField()
    type = s.CharField()
    model_change = s.CharField(allow_blank=True)
    model_name = s.CharField(allow_blank=True)
    application_no = s.CharField(allow_blank=True)
    state = s.CharField()
    state_label = s.DictField()
    created_at = s.DateTimeField()


class PortalOverviewSerializer(s.Serializer[None]):
    licence = PortalCompanyLicence(allow_null=True)
    open_renewal = s.UUIDField(allow_null=True)
    models = PortalModelRow(many=True)
    applications = PortalApplicationRow(many=True)


class PortalChannelsSerializer(s.Serializer[None]):
    channels = s.ListField(child=s.DictField())


class PortalPaymentStarted(s.Serializer[None]):
    payment_no = s.CharField()
    redirect_url = s.CharField(allow_blank=True)
    instructions = s.CharField(allow_blank=True)


def _company_licence(maker: Manufacturer) -> dict[str, Any] | None:
    licence = company_apps.company_licence(maker)
    if licence is None:
        return None
    until = licence.valid_until
    return {
        "id": licence.pk,
        "licence_no": licence.licence_no,
        "status": licence.status,
        "valid_until": until,
        "days_left": (until - timezone.localdate()).days if until else None,
        "valid": licensing_selectors.is_valid(licence),
    }


def _row(app: Application) -> dict[str, Any]:
    from apps.licensing.models import Licence

    form = app.form_data or {}
    part = form.get("licence") or {}
    name = ((form.get("sections") or {}).get("model") or {}).get("model_name", "")
    if part.get("target"):
        target = Licence.objects.filter(pk=part["target"]).first()
        name = licensing_selectors.subject_label(target)["en"] if target else ""
    payload = common_payload(app)
    return {
        "id": app.pk,
        "type": app.type,
        "model_change": part.get("change", ""),
        "model_name": name,
        "application_no": app.application_no,
        "state": app.state,
        "state_label": payload["state_label"],
        "created_at": app.created_at,
    }


def _models(maker: Manufacturer) -> list[dict[str, Any]]:
    company = company_apps.company_licence(maker)
    open_by_target = {
        ((a.form_data or {}).get("licence") or {}).get("target"): a.pk
        for a in company_apps.open_applications(maker).filter(type=ApplicationType.MODEL_APPROVAL)
    }
    rows = []
    for model in ApprovedModel.objects.filter(
        manufacturer=maker, status=ModelStatus.APPROVED
    ).order_by("model_name"):
        licence = company_apps.model_licence(maker, model.pk)
        rows.append(
            {
                "id": model.pk,
                "model_name": model.model_name,
                "seats": model.passenger_capacity,
                "licence": (
                    {
                        "id": licence.pk,
                        "licence_no": licence.licence_no,
                        "status": licence.status,
                        "quota_total": licence.quota_total or 0,
                        "quota_used": licence.quota_used,
                        "remaining": max((licence.quota_total or 0) - licence.quota_used, 0),
                        "can_increase": company_apps.can_increase(licence, company),
                    }
                    if licence
                    else None
                ),
                "open_application": open_by_target.get(str(licence.pk)) if licence else None,
            }
        )
    return rows


class PortalApplicationViewSet(viewsets.GenericViewSet):
    permission_classes = [HasPermission]
    permission_map = {
        "overview": PAGE,
        "form_choices": PAGE,
        "pay_channels": PAGE,
        "retrieve": PAGE,
        "create": APPLY,
        "form": APPLY,
        "documents": APPLY,
        "submit": APPLY,
        "withdraw": APPLY,
        "pay": APPLY,
    }
    serializer_class = LicenceApplicationSerializer
    lookup_value_regex = "[0-9a-f-]{36}"
    queryset = Application.objects.none()

    def _app(self, pk: Any) -> Application:
        app = company_apps.applications(maker_of(self.request)).filter(pk=pk).first()
        if app is None:
            raise NotFound()
        return app

    def _out(self, app: Application, code: int = status.HTTP_200_OK) -> Response:
        app.refresh_from_db()
        return Response(common_payload(app), status=code)

    @extend_schema(responses={200: PortalOverviewSerializer})
    @action(detail=False, methods=["get"])
    def overview(self, request: Request) -> Response:
        maker = maker_of(request)
        apps = list(company_apps.applications(maker)[:50])
        renewal = next(
            (
                a.pk
                for a in apps
                if a.type == ApplicationType.LICENCE_RENEWAL and a.state in LICENCE_OPEN_STATES
            ),
            None,
        )
        data = {
            "licence": _company_licence(maker),
            "open_renewal": renewal,
            "models": _models(maker),
            "applications": [_row(a) for a in apps],
        }
        return Response(PortalOverviewSerializer(cast(Any, data)).data)

    @extend_schema(responses={200: ManufacturerFormOptionsSerializer})
    @action(detail=False, methods=["get"], url_path="options")
    def form_choices(self, request: Request) -> Response:
        # not named ``options``: that is the view's HTTP OPTIONS handler
        from apps.fleet import manufacturers

        seats = manufacturers.allowed_seats(maker_of(request))
        return Response(views.form_options(seats=seats))

    @extend_schema(responses={200: PortalChannelsSerializer})
    @action(detail=False, methods=["get"], url_path="pay-channels")
    def pay_channels(self, request: Request) -> Response:
        maker_of(request)
        online = [c for c in channels.listing() if c.get("mode") == "CHECKOUT"]
        return Response({"channels": online})

    @extend_schema(request=PortalStartInput, responses={201: LicenceApplicationSerializer})
    def create(self, request: Request) -> Response:
        body = PortalStartInput(data=request.data)
        body.is_valid(raise_exception=True)
        app = company_apps.start(
            actor=cast(User, request.user),
            maker=maker_of(request),
            kind=body.validated_data["kind"],
            model_licence_id=body.validated_data.get("model_licence"),
            request=request,
        )
        return self._out(app, status.HTTP_201_CREATED)

    @extend_schema(responses={200: LicenceApplicationSerializer})
    def retrieve(self, request: Request, pk: Any = None) -> Response:
        return self._out(self._app(pk))

    @extend_schema(request=LicenceAppFormInput, responses={200: LicenceApplicationSerializer})
    @action(detail=True, methods=["put"])
    def form(self, request: Request, pk: Any = None) -> Response:
        app = self._app(pk)
        body = LicenceAppFormInput(data=request.data)
        body.is_valid(raise_exception=True)
        app = licence_apps.save_form(
            actor=request.user,
            application=app,
            sections=body.validated_data["sections"],
            request=request,
        )
        return self._out(app)

    @extend_schema(request=LicenceAppDocumentsInput, responses={200: LicenceApplicationSerializer})
    @action(detail=True, methods=["post"])
    def documents(self, request: Request, pk: Any = None) -> Response:
        app = self._app(pk)
        body = LicenceAppDocumentsInput(data=request.data)
        body.is_valid(raise_exception=True)
        licence_apps.attach_documents(
            actor=request.user,
            application=app,
            documents=body.validated_data["documents"],
            request=request,
        )
        return self._out(app)

    @extend_schema(request=None, responses={200: LicenceApplicationSerializer})
    @action(detail=True, methods=["post"])
    def submit(self, request: Request, pk: Any = None) -> Response:
        app = licence_apps.submit(actor=request.user, application=self._app(pk), request=request)
        return self._out(app)

    @extend_schema(request=LicenceAppReasonInput, responses={200: LicenceApplicationSerializer})
    @action(detail=True, methods=["post"])
    def withdraw(self, request: Request, pk: Any = None) -> Response:
        app = self._app(pk)
        body = LicenceAppReasonInput(data=request.data)
        body.is_valid(raise_exception=True)
        app = licence_apps.withdraw(
            actor=request.user,
            application=app,
            reason=body.validated_data["reason"],
            request=request,
        )
        return self._out(app)

    @extend_schema(request=PayRequestSerializer, responses={201: PortalPaymentStarted})
    @action(detail=True, methods=["post"])
    def pay(self, request: Request, pk: Any = None) -> Response:
        """Start paying the open fee online; the browser goes to ``redirect_url``."""
        app = self._app(pk)
        body = PayRequestSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        payment = company_apps.pay(
            actor=cast(User, request.user),
            application=app,
            channel=body.validated_data["channel"],
            return_url=f"{links.officer_base()}/officer/manufacturer/applications/{app.pk}",
            idempotency_key=request.headers.get("Idempotency-Key", ""),
            request=request,
        )
        data = {
            "payment_no": payment.payment_no,
            "redirect_url": payment.redirect_url,
            "instructions": payment.instructions,
        }
        return Response(PortalPaymentStarted(cast(Any, data)).data, status=status.HTTP_201_CREATED)
