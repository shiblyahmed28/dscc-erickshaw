"""Registration endpoints, mounted at /api/v1/fleet/registrations/. They live in ``workflow``
because regenerating documents and re-issuing the QR use the issuance orchestrator (fleet cannot
import it). Registrations are scoped by their vehicle's zone; one outside it is a 404."""

from typing import Any, cast

from django.db.models import QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.routers import SimpleRouter

from apps.compliance import eligibility
from apps.core import audit, storage
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import HasPermission, user_has_permission
from apps.fleet import selectors as fleet_selectors
from apps.fleet.models import Registration
from apps.iam.models import User

from . import card_print, issuance, plate_print
from . import handover as handover_module
from . import registration_serializers as ser
from . import requests as requests_module
from . import service_requests as service_requests_module

READ = "page.vehicles"
SUSPEND_FOR_CASE = "registration.suspend_for_case"
PRINT = "registration.print_plate"
PRINT_CARD = "registration.print_card"
REPRINT_DEFECT = "card.reprint_defect"
ISSUE = "registration.issue_documents"
HANDOVER = "registration.handover"


def _user(request: Request) -> User:
    return cast(User, request.user)


class RegistrationViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    permission_classes = [HasPermission]
    permission_map = {
        "list": READ,
        "retrieve": READ,
        "plate_pdf": PRINT,
        "print_status": PRINT,
        "print_fee_invoice": PRINT,
        "print_plate": PRINT,
        "card_pdf": PRINT_CARD,
        "card_status": PRINT_CARD,
        "card_fee_invoice": PRINT_CARD,
        "print_card": PRINT_CARD,
        "card_owner_photo": PRINT_CARD,
        "card_reprint_defect": REPRINT_DEFECT,
        "blue_book_pdf": ISSUE,
        "regenerate": ISSUE,
        "reissue_qr": ISSUE,
        "requests": READ,  # the type-specific permission is checked in the action
        "fitness_renewal": READ,  # POST needs ``application.create_counter`` (checked below)
        "handover": HANDOVER,
        "handover_start": HANDOVER,
        "handover_resend": HANDOVER,
        "handover_verify": HANDOVER,
        "handover_cancel": HANDOVER,
        "service_requests": "application.create_counter",
        # a suspension because of an enforcement case needs its own permission (X1.3)
        "suspend": ("registration.suspend", SUSPEND_FOR_CASE),
        "reinstate": "registration.suspend",
        "history": READ,
    }
    serializer_class = ser.RegistrationSerializer

    def _write_permission(self, action_name: str) -> str | None:
        """The permission of a write whose own check is made inside the action."""
        if action_name in ("reissue_qr", "regenerate"):
            return ISSUE
        if action_name == "card_owner_photo":
            return PRINT_CARD
        if action_name == "card_reprint_defect":
            return REPRINT_DEFECT
        if action_name == "requests":  # a transfer, a duplicate or a cancellation
            data = self.request.data
            kind = data.get("type") if isinstance(data, dict) else None
            return REQUEST_PERMISSION.get(str(kind))
        if action_name == "fitness_renewal" and self.request.method == "POST":
            return "application.create_counter"
        return None

    def _suspend_permission(self) -> str:
        data = self.request.data
        has_case = isinstance(data, dict) and bool(data.get("case_id"))
        return SUSPEND_FOR_CASE if has_case else "registration.suspend"

    def get_queryset(self) -> QuerySet[Registration]:
        # a write is scoped by the permission that allows it, never by the (often wider) vehicles
        # page: handover (W7 audit), suspend and service requests (W8 check)
        action_name = str(getattr(self, "action", ""))
        permission = READ
        if action_name.startswith("handover"):
            permission = HANDOVER
        elif action_name == "suspend":
            permission = self._suspend_permission()
        elif action_name in ("reinstate", "service_requests"):
            permission = str(self.permission_map[action_name])
        else:
            # for the others, a user without the right at all keeps the read scope, so the
            # action's own check still answers 403
            wanted = self._write_permission(action_name)
            if wanted and user_has_permission(_user(self.request), wanted):
                permission = wanted
        visible = fleet_selectors.scope_vehicles(_user(self.request), permission=permission).values(
            "pk"
        )
        qs = (
            Registration.objects.select_related("op_zone", "vehicle", "owner_person")
            .prefetch_related("number_history")
            .filter(vehicle__in=visible)
        )
        p = self.request.query_params
        if p.get("zone"):
            qs = qs.filter(op_zone__code=p["zone"])
        if p.get("status"):
            qs = qs.filter(status=p["status"])
        if p.get("vehicle"):
            qs = qs.filter(vehicle_id=p["vehicle"])
        if p.get("application"):
            qs = qs.filter(application_id=p["application"])
        if p.get("eligible") in ("true", "1"):
            qs = eligibility.eligible_queryset(qs)
        elif p.get("eligible") in ("false", "0"):
            qs = qs.exclude(pk__in=eligibility.eligible_queryset(qs).values("pk"))
        if p.get("search"):
            qs = fleet_selectors.registration_search(qs, p["search"])
        return qs

    def _link(self, request: Request, reg: Registration, file: Any, kind: str) -> Response:
        if file is None:
            raise BusinessRuleError(
                "FILE_NOT_FOUND",
                "ফাইলটি এখনও তৈরি হয়নি, পুনরায় তৈরি করুন।",
                "The file has not been made yet; regenerate the documents.",
                status=404,
            )
        url, expires = storage.presign_get(file.object_key, file.original_name)
        audit.record(
            actor=_user(request),
            action=AuditAction.EXPORT,
            entity="fleet.registration",
            entity_id=reg.pk,
            after={"document": kind, "registration_no": reg.registration_no},
            request=request,
        )
        return Response({"url": url, "expires_at": expires.isoformat(), "kind": kind})

    def _book(self, reg: Registration) -> Any:
        return reg.blue_books.filter(superseded_by__isnull=True).first()

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], url_path="plate-pdf", pagination_class=None)
    def plate_pdf(self, request: Request, pk: str) -> Response:
        """The latest plate that was printed (nothing is made here)."""
        reg = self.get_object()
        last = reg.document_prints.filter(doc_type="PLATE").select_related("file").first()
        return self._link(request, reg, last.file if last else None, "plate")

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], url_path="print-status", pagination_class=None)
    def print_status(self, request: Request, pk: str) -> Response:
        """Can the plate be printed now? If not, the reasons and the unpaid invoices."""
        return Response(plate_print.status(self.get_object()))

    @extend_schema(request=None, responses={201: dict})
    @action(detail=True, methods=["post"], url_path="print-fee-invoice")
    def print_fee_invoice(self, request: Request, pk: str) -> Response:
        invoice = plate_print.create_fee_invoice(
            actor=_user(request), registration=self.get_object(), request=request
        )
        return Response({"id": str(invoice.pk), "invoice_no": invoice.invoice_no}, status=201)

    @extend_schema(request=None, responses={201: dict})
    @action(detail=True, methods=["post"], url_path="print-plate")
    def print_plate(self, request: Request, pk: str) -> Response:
        """Print the plate: only after the checks; uses one paid print-fee invoice."""
        reg = self.get_object()
        row = plate_print.print_plate(actor=_user(request), registration=reg, request=request)
        response = self._link(request, reg, row.file, "plate")
        response.status_code = 201
        return response

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], url_path="card-pdf", pagination_class=None)
    def card_pdf(self, request: Request, pk: str) -> Response:
        """The latest card that was printed (nothing is made here)."""
        reg = self.get_object()
        last = reg.document_prints.filter(doc_type="CARD").select_related("file").first()
        return self._link(request, reg, last.file if last else None, "card")

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], url_path="card-status", pagination_class=None)
    def card_status(self, request: Request, pk: str) -> Response:
        return Response(card_print.status(self.get_object()))

    @extend_schema(request=None, responses={201: dict})
    @action(detail=True, methods=["post"], url_path="card-fee-invoice")
    def card_fee_invoice(self, request: Request, pk: str) -> Response:
        invoice = card_print.create_fee_invoice(
            actor=_user(request), registration=self.get_object(), request=request
        )
        return Response({"id": str(invoice.pk), "invoice_no": invoice.invoice_no}, status=201)

    @extend_schema(request=None, responses={201: dict})
    @action(detail=True, methods=["post"], url_path="print-card")
    def print_card(self, request: Request, pk: str) -> Response:
        """Print the card (two pages): only after the checks; uses one paid fee invoice."""
        reg = self.get_object()
        row = card_print.print_card(actor=_user(request), registration=reg, request=request)
        response = self._link(request, reg, row.file, "card")
        response.status_code = 201
        return response

    @extend_schema(request=ser.CardOwnerPhotoSerializer, responses={201: dict})
    @action(detail=True, methods=["post"], url_path="card-owner-photo")
    def card_owner_photo(self, request: Request, pk: str) -> Response:
        """The officer adds the owner's photo when the card has none (audited)."""
        body = ser.CardOwnerPhotoSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        doc = card_print.upload_owner_photo(
            actor=_user(request),
            registration=self.get_object(),
            file_id=body.validated_data["file_id"],
            request=request,
        )
        return Response({"id": str(doc.pk)}, status=201)

    @extend_schema(request=ser.CardReprintSerializer, responses={201: dict})
    @action(detail=True, methods=["post"], url_path="card-reprint-defect")
    def card_reprint_defect(self, request: Request, pk: str) -> Response:
        """Super admin: re-print the current cycle's card without a new fee invoice."""
        body = ser.CardReprintSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        reg = self.get_object()
        row = card_print.reprint_defective(
            actor=_user(request),
            registration=reg,
            reason=body.validated_data["reason"],
            request=request,
        )
        response = self._link(request, reg, row.file, "card")
        response.status_code = 201
        return response

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], url_path="blue-book-pdf", pagination_class=None)
    def blue_book_pdf(self, request: Request, pk: str) -> Response:
        reg = self.get_object()
        book = self._book(reg)
        return self._link(request, reg, book.file if book else None, "blue_book")

    @extend_schema(request=None, responses={200: ser.RegistrationSerializer})
    @action(detail=True, methods=["post"])
    def regenerate(self, request: Request, pk: str) -> Response:
        reg = self.get_object()
        issuance.regenerate_documents(registration=reg, actor=_user(request))
        return Response(self.get_serializer(self.get_queryset().get(pk=reg.pk)).data)

    @extend_schema(request=ser.RequestSerializer, responses={201: dict})
    @action(detail=True, methods=["post"], url_path="requests")
    def requests(self, request: Request, pk: str) -> Response:
        """Counter: start a transfer, duplicate or cancellation from this registration. The
        permission depends on the type; the application then follows its approval chain."""
        body = ser.RequestSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = dict(body.validated_data)
        kind = data.pop("type")
        if not user_has_permission(_user(request), REQUEST_PERMISSION[kind]):
            raise PermissionDenied()
        app = requests_module.create_request(
            actor=_user(request),
            type=kind,
            registration=self.get_object(),
            data={k: str(v) for k, v in data.items()},
            request=request,
        )
        return Response(
            {"id": str(app.pk), "application_no": app.application_no, "flags": app.flags},
            status=201,
        )

    @extend_schema(request=ser.ServiceRequestSerializer, responses={201: dict})
    @action(detail=True, methods=["post"], url_path="service-requests")
    def service_requests(self, request: Request, pk: str) -> Response:
        """Counter: start a W8.1 service request (owner data, vehicle/battery, transfer, driver
        change) from this registration. It follows the pay → DSCC verification → done flow."""
        if not user_has_permission(_user(request), "application.create_counter"):
            raise PermissionDenied()
        body = ser.ServiceRequestSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        app = service_requests_module.create_service_request(
            actor=_user(request),
            type=body.validated_data["type"],
            registration=self.get_object(),
            data=dict(body.validated_data.get("payload") or {}),
            files=dict(body.validated_data["files"]),
            request=request,
        )
        return Response(
            {"id": str(app.pk), "application_no": app.application_no, "flags": app.flags},
            status=201,
        )

    @extend_schema(request=None, responses={200: dict, 201: dict})
    @action(detail=True, methods=["get", "post"], url_path="fitness-renewal")
    def fitness_renewal(self, request: Request, pk: str) -> Response:
        """GET: can a fitness renewal start (fitness state, days left, why not). POST (counter):
        start it for the owner; it follows the FITNESS_RENEWAL chain."""
        from . import renewals

        reg = self.get_object()
        if request.method == "GET":
            return Response(renewals.status(reg))
        if not user_has_permission(_user(request), "application.create_counter"):
            raise PermissionDenied()
        app = renewals.create_fitness_renewal(
            actor=_user(request), registration=reg, channel="COUNTER", request=request
        )
        return Response({"id": str(app.pk), "application_no": app.application_no}, status=201)

    # ------------------------------------------------------------ handover (W7.2)

    def _open_handover(self, reg: Registration) -> Any:
        row = reg.handovers.filter(status="STARTED").first()
        if row is None:
            raise BusinessRuleError.from_code("HANDOVER_NOT_OPEN")
        return row

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], url_path="handover")
    def handover(self, request: Request, pk: str) -> Response:
        """The handover screen: ready?, the owner's contacts, the items, the log."""
        return Response(handover_module.status(self.get_object()))

    @extend_schema(request=ser.HandoverStartSerializer, responses={200: dict})
    @action(detail=True, methods=["post"], url_path="handover/start")
    def handover_start(self, request: Request, pk: str) -> Response:
        body = ser.HandoverStartSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        reg = self.get_object()
        handover_module.start(
            actor=_user(request),
            registration=reg,
            channel=body.validated_data["channel"],
            request=request,
        )
        return Response(handover_module.status(reg))

    @extend_schema(request=None, responses={200: dict})
    @action(detail=True, methods=["post"], url_path="handover/resend")
    def handover_resend(self, request: Request, pk: str) -> Response:
        reg = self.get_object()
        handover_module.resend(
            actor=_user(request), handover=self._open_handover(reg), request=request
        )
        return Response(handover_module.status(reg))

    @extend_schema(request=ser.HandoverVerifySerializer, responses={200: dict})
    @action(detail=True, methods=["post"], url_path="handover/verify")
    def handover_verify(self, request: Request, pk: str) -> Response:
        body = ser.HandoverVerifySerializer(data=request.data)
        body.is_valid(raise_exception=True)
        reg = self.get_object()
        handover_module.verify(
            actor=_user(request),
            handover=self._open_handover(reg),
            code=body.validated_data["code"],
            items=body.validated_data["items"],
            other_items=body.validated_data["other_items"],
            request=request,
        )
        return Response(handover_module.status(reg))

    @extend_schema(request=ser.ReasonSerializer, responses={200: dict})
    @action(detail=True, methods=["post"], url_path="handover/cancel")
    def handover_cancel(self, request: Request, pk: str) -> Response:
        body = ser.ReasonSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        reg = self.get_object()
        handover_module.cancel(
            actor=_user(request),
            handover=self._open_handover(reg),
            reason=body.validated_data["reason"],
            request=request,
        )
        return Response(handover_module.status(reg))

    @extend_schema(request=ser.ReasonSerializer, responses={200: ser.RegistrationSerializer})
    @action(detail=True, methods=["post"], url_path="reissue-qr")
    def reissue_qr(self, request: Request, pk: str) -> Response:
        body = ser.ReasonSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        reg = self.get_object()
        issuance.reissue_qr(
            registration=reg, reason=body.validated_data["reason"], actor=_user(request)
        )
        issuance.regenerate_documents(registration=reg, actor=_user(request))
        return Response(self.get_serializer(self.get_queryset().get(pk=reg.pk)).data)

    @extend_schema(request=ser.SuspendSerializer, responses={200: ser.RegistrationSerializer})
    @action(detail=True, methods=["post"], url_path="suspend")
    def suspend(self, request: Request, pk: str) -> Response:
        """Suspend this registration (a DSCC officer, with a reason). With ``case_id`` it is a
        suspension because of that enforcement case: it needs ``registration.suspend_for_case``,
        the case must be about this registration's vehicle, and the status history links it."""
        body = ser.SuspendSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        case_id = body.validated_data.get("case_id")
        needed = SUSPEND_FOR_CASE if case_id else "registration.suspend"
        if not user_has_permission(_user(request), needed):
            raise PermissionDenied()
        from apps.fleet import registration_services

        reg = self.get_object()
        if case_id:
            from apps.enforcement import selectors as enforcement_selectors

            if not enforcement_selectors.case_is_about(case_id, reg, _user(request)):
                raise BusinessRuleError.from_code("CASE_NOT_FOR_REGISTRATION")
        reg = registration_services.suspend_registration(
            actor=_user(request),
            registration=reg,
            reason=body.validated_data["reason"],
            case_id=case_id,
        )
        return Response(self.get_serializer(self.get_queryset().get(pk=reg.pk)).data)

    @extend_schema(request=ser.ReasonSerializer, responses={200: ser.RegistrationSerializer})
    @action(detail=True, methods=["post"], url_path="reinstate")
    def reinstate(self, request: Request, pk: str) -> Response:
        """Lift a suspension (a DSCC officer, with a reason)."""
        from apps.fleet import registration_services

        body = ser.ReasonSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        reg = registration_services.reinstate_registration(
            actor=_user(request),
            registration=self.get_object(),
            reason=body.validated_data["reason"],
        )
        return Response(self.get_serializer(self.get_queryset().get(pk=reg.pk)).data)

    @extend_schema(responses={200: ser.RegistrationHistorySerializer(many=True)})
    @action(detail=True, methods=["get"], url_path="history", pagination_class=None)
    def history(self, request: Request, pk: str) -> Response:
        """Every status change of this registration, oldest first."""
        rows = self.get_object().status_history.select_related("actor").order_by("at", "created_at")
        return Response(ser.RegistrationHistorySerializer(rows, many=True).data)


REQUEST_PERMISSION = {
    "TRANSFER": "registration.transfer",
    "CANCEL": "registration.cancel",
    "DUPLICATE_PLATE": ISSUE,
    "DUPLICATE_BLUE_BOOK": ISSUE,
}


router = SimpleRouter()
router.register("registrations", RegistrationViewSet, basename="fleet-registration")
