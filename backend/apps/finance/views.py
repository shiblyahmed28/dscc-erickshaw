"""Fee API (docs/API.md `finance`): the fee table, versioned changes and a quote helper.

View needs ``page.settings`` (the quote also ``page.revenue``); every change needs
``settings.fees_manage``. ``?dry_run=true`` only reports what a change would do.
"""

from datetime import date
from typing import Any
from uuid import UUID

from django.conf import settings
from django.db.models import QuerySet
from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core import audit, storage
from apps.core.config_views import version_status
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import HasPermission, user_has_permission
from apps.fleet import selectors as fleet_selectors
from apps.fleet.models import Registration
from apps.person.models import Person

from . import documents, fees, invoices, mushak, payees, selectors, services, tax, tax_services
from .enums import OPEN_INVOICE_STATUSES, RETIRED_FEES, FeeCode, InvoiceKind
from .models import FeeType, Invoice, Mushak63, TaxSetting
from .serializers import (
    FeeChangeSerializer,
    FeeEditSerializer,
    FeeReasonSerializer,
    FeeVersionSerializer,
    InvoiceCancelSerializer,
    InvoiceCreateSerializer,
    InvoiceNidSearchSerializer,
    InvoiceSerializer,
    MushakReasonSerializer,
    MushakSerializer,
    MushakSettingsSerializer,
    QuoteInputSerializer,
    TaxChangeSerializer,
    TaxPreviewSerializer,
    TaxVersionSerializer,
)

VIEW = "page.settings"
WRITE = "settings.fees_manage"


def _dry_run(request: Request) -> bool:
    return str(request.query_params.get("dry_run", "")).lower() in {"1", "true", "yes"}


def _plan_response(outcome: services.Outcome, *, created: bool) -> Response:
    body: dict[str, Any] = {"plan": outcome.plan.as_dict(), "fee": None}
    if outcome.fee is not None:
        body["fee"] = FeeVersionSerializer(outcome.fee).data
    code = status.HTTP_201_CREATED if (created and outcome.fee is not None) else status.HTTP_200_OK
    return Response(body, status=code)


class FeeTypesView(APIView):
    """``GET /finance/fee-types/``: one row per fee code with the current and the next version."""

    permission_classes = [HasPermission]
    permission_map = {"get": VIEW}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        today = timezone.localdate()
        by_code: dict[str, list[FeeType]] = {}
        for row in FeeType.objects.order_by("code", "effective_from"):
            by_code.setdefault(row.code, []).append(row)
        out = []
        for code in (c for c in FeeCode.values if c not in RETIRED_FEES):  # audit X1
            rows = by_code.get(code, [])
            current = next((r for r in rows if version_status(r, today) == "CURRENT"), None)
            upcoming = next((r for r in rows if version_status(r, today) == "FUTURE"), None)
            shown = current or (rows[0] if rows else None)  # not yet in effect: still has a name
            out.append(
                {
                    "code": code,
                    "name_bn": shown.name_bn if shown else "",
                    "name_en": shown.name_en if shown else "",
                    "passenger_capacity": shown.passenger_capacity if shown else None,
                    "pending": bool(current is None or not current.is_active),
                    "current": FeeVersionSerializer(current).data if current else None,
                    "next": FeeVersionSerializer(upcoming).data if upcoming else None,
                    "version_count": len(rows),
                }
            )
        return Response(out)


class FeeVersionsView(APIView):
    """``GET`` the history of one fee code; ``POST`` a change from a date."""

    permission_classes = [HasPermission]
    permission_map = {"get": VIEW, "post": WRITE}

    @extend_schema(responses=FeeVersionSerializer(many=True))
    def get(self, request: Request, code: str) -> Response:
        if code not in FeeCode.values:
            raise NotFound()
        rows = FeeType.objects.filter(code=code).order_by("effective_from")
        return Response(FeeVersionSerializer(rows, many=True).data)

    @extend_schema(request=FeeChangeSerializer, responses={201: dict, 200: dict})
    def post(self, request: Request, code: str) -> Response:
        ser = FeeChangeSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        outcome = services.change_fee(
            actor=request.user,
            code=code,
            amount=d["amount"],
            effective_from=d["effective_from"],
            gazette_ref=d["gazette_ref"],
            reason=d["reason"],
            is_active=d["is_active"],
            vat_applicable=d["vat_applicable"],
            tax_applicable=d["tax_applicable"],
            dry_run=_dry_run(request),
        )
        return _plan_response(outcome, created=True)


class FeeVersionDetailView(APIView):
    """``PATCH/DELETE /finance/fee-types/versions/{id}/``: versions that have not started yet."""

    permission_classes = [HasPermission]
    permission_map = {"patch": WRITE, "delete": WRITE}

    def _fee(self, pk: str) -> FeeType:
        fee = FeeType.objects.filter(pk=pk).first()
        if fee is None:
            raise NotFound()
        return fee

    @extend_schema(request=FeeEditSerializer, responses={200: dict})
    def patch(self, request: Request, pk: str) -> Response:
        ser = FeeEditSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        outcome = services.edit_future_fee(
            actor=request.user,
            fee=self._fee(pk),
            reason=d["reason"],
            amount=d.get("amount"),
            is_active=d.get("is_active"),
            vat_applicable=d.get("vat_applicable"),
            tax_applicable=d.get("tax_applicable"),
            effective_from=d.get("effective_from"),
            gazette_ref=d.get("gazette_ref"),
            dry_run=_dry_run(request),
        )
        return _plan_response(outcome, created=False)

    @extend_schema(request=FeeReasonSerializer, responses={200: dict})
    def delete(self, request: Request, pk: str) -> Response:
        ser = FeeReasonSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        outcome = services.delete_future_fee(
            actor=request.user,
            fee=self._fee(pk),
            reason=ser.validated_data["reason"],
            dry_run=_dry_run(request),
        )
        return _plan_response(outcome, created=False)


class FeeQuoteView(APIView):
    """``GET /finance/fees/quote/?code=REG_2P&capacity=2&on=2026-12-01``: the amount on a date."""

    permission_classes = [HasPermission]
    permission_map = {"get": (VIEW, "page.revenue")}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        code = str(request.query_params.get("code", ""))
        capacity_text = request.query_params.get("capacity")
        on_text = request.query_params.get("on")
        try:
            capacity = int(capacity_text) if capacity_text else None
            on = date.fromisoformat(on_text) if on_text else None
        except ValueError as exc:
            raise ValidationError({"detail": "capacity must be a number and on a date."}) from exc
        quote = fees.get_fee(code, on=on, capacity=capacity)
        priced = tax.quote_lines([(code, 1)], on=on)  # R4.1: the same figure an invoice would show
        return Response(
            {
                "code": quote.code,
                "amount": f"{quote.amount:.2f}",
                "fee_type_id": str(quote.fee_type_id),
                "gazette_ref": quote.gazette_ref,
                "on": (on or timezone.localdate()).isoformat(),
                "vat": f"{priced.vat:.2f}",
                "tax": f"{priced.tax:.2f}",
                "total": f"{priced.total:.2f}",
                "vat_rate": f"{priced.rates.vat_rate:.2f}",
                "show_tax": priced.show_tax,
            }
        )


class PriceQuoteView(APIView):
    """``POST /finance/quote/`` ``{lines: [{code, quantity}], on?}``: base, VAT, Tax and the total
    payable for fee lines on a date, exactly as an invoice would carry them (R4.1)."""

    permission_classes = [HasPermission]
    permission_map = {"post": (VIEW, "page.revenue", "invoice.create")}

    @extend_schema(request=QuoteInputSerializer, responses={200: dict})
    def post(self, request: Request) -> Response:
        ser = QuoteInputSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        priced = tax.quote_lines([(x["code"], x["quantity"]) for x in d["lines"]], on=d.get("on"))
        return Response(priced.as_dict())


# ------------------------------------------------------------------ VAT and Tax (R4.1)

TAX_WRITE = "finance.tax_manage"


def _tax_plan_response(outcome: tax_services.Outcome, *, created: bool) -> Response:
    body: dict[str, Any] = {"plan": outcome.plan.as_dict(), "setting": None}
    if outcome.setting is not None:
        body["setting"] = TaxVersionSerializer(outcome.setting).data
    code = status.HTTP_201_CREATED if (created and outcome.setting) else status.HTTP_200_OK
    return Response(body, status=code)


class TaxSettingView(APIView):
    """``GET`` the versions (current, upcoming, past); ``POST`` a change from a date."""

    permission_classes = [HasPermission]
    permission_map = {"get": VIEW, "post": TAX_WRITE}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        rows = TaxSetting.objects.order_by("effective_from")
        today = timezone.localdate()
        current = next((r for r in rows if version_status(r, today) == "CURRENT"), None)
        return Response(
            {
                "current": TaxVersionSerializer(current).data if current else None,
                "versions": TaxVersionSerializer(rows, many=True).data,
            }
        )

    @extend_schema(request=TaxChangeSerializer, responses={201: dict, 200: dict})
    def post(self, request: Request) -> Response:
        ser = TaxChangeSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        outcome = tax_services.change_tax_setting(
            actor=request.user, dry_run=_dry_run(request), **ser.validated_data
        )
        return _tax_plan_response(outcome, created=True)


class TaxVersionDetailView(APIView):
    """``DELETE /finance/tax/versions/{id}/``: a version that has not started yet."""

    permission_classes = [HasPermission]
    permission_map = {"delete": TAX_WRITE}

    @extend_schema(request=FeeReasonSerializer, responses={200: dict})
    def delete(self, request: Request, pk: str) -> Response:
        row = TaxSetting.objects.filter(pk=pk).first()
        if row is None:
            raise NotFound()
        ser = FeeReasonSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        outcome = tax_services.delete_future_setting(
            actor=request.user,
            setting=row,
            reason=ser.validated_data["reason"],
            dry_run=_dry_run(request),
        )
        return _tax_plan_response(outcome, created=False)


class TaxPreviewView(APIView):
    """``POST /finance/tax/preview/``: the settings page's calculator (nothing is saved)."""

    permission_classes = [HasPermission]
    permission_map = {"post": VIEW}

    @extend_schema(request=TaxPreviewSerializer, responses={200: dict})
    def post(self, request: Request) -> Response:
        ser = TaxPreviewSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        vat_rate, mode, value = tax_services.parse_rates(
            d["vat_rate"], d["tax_mode"], d["tax_value"]
        )
        amount = services.parse_amount(d["amount"])
        line = tax.preview(
            amount=amount,
            quantity=d["quantity"],
            rates={"vat_rate": vat_rate, "tax_mode": mode, "tax_value": value},
            vat=d["vat_applicable"],
            tax=d["tax_applicable"],
        )
        return Response(
            {
                "base": f"{line.base:.2f}",
                "vat": f"{line.vat:.2f}",
                "tax": f"{line.tax:.2f}",
                "total": f"{line.total:.2f}",
            }
        )


# ------------------------------------------------------------------ invoices (P4.1)

REVENUE = "page.revenue"
CREATE_INVOICE = "invoice.create"
CANCEL_INVOICE = "invoice.cancel"
PAY_COUNTER = "payment.record_counter"
INSPECT = "inspection.record"


def invoice_pdf_link(
    invoice: Invoice, *, actor: Any, request: Request | None = None
) -> dict[str, Any]:
    """Render the invoice PDF when missing or older than the invoice, then a short-lived link."""
    file = invoice.pdf
    if file is None or file.created_at < invoice.updated_at:
        file = documents.render_invoice(invoice, actor=actor)
        invoice.pdf = file
        invoice.save(update_fields=["pdf"])
    url, expires = storage.presign_get(file.object_key, file.original_name)
    audit.record(
        actor=actor,
        action=AuditAction.EXPORT,
        entity="finance.invoice",
        entity_id=invoice.pk,
        after={"document": "invoice_pdf", "invoice_no": invoice.invoice_no},
        request=request,
    )
    return {"url": url, "expires_at": expires.isoformat()}


class InvoiceViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Staff invoices, scoped to the vehicles the user sees through ``page.revenue``."""

    permission_classes = [HasPermission]
    permission_map = {
        "list": REVENUE,
        "retrieve": REVENUE,
        "search_by_nid": REVENUE,
        "create": CREATE_INVOICE,
        "cancel": CANCEL_INVOICE,
        "pdf": REVENUE,
        "mock_pay": (PAY_COUNTER, INSPECT),
    }
    serializer_class = InvoiceSerializer

    def get_queryset(self) -> QuerySet[Invoice]:
        qs = selectors.visible_invoices(self.request.user)
        if self.action == "mock_pay":  # an inspector also reaches the fitness fee of their vehicles
            vehicles = fleet_selectors.scope_vehicles(self.request.user, permission=INSPECT)
            qs = (
                qs
                | selectors.invoice_queryset().filter(
                    kind=InvoiceKind.FITNESS, inspections__vehicle__in=vehicles.values("pk")
                )
            ).distinct()
        p = self.request.query_params
        for key in (
            "application",
            "registration",
            "payer",
        ):  # X2 audit: a bad id is a 400, not a 500
            if p.get(key):
                try:
                    UUID(p[key])
                except ValueError:
                    raise ValidationError({key: "must be an id."}) from None
        if p.get("status") == "OPEN":  # X2.3: UNPAID and PARTIAL, what the counter can still take
            qs = qs.filter(status__in=OPEN_INVOICE_STATUSES)
        elif p.get("status"):
            qs = qs.filter(status=p["status"])
        if p.get("application"):
            qs = qs.filter(application_id=p["application"])
        if p.get("kind"):
            qs = qs.filter(kind=p["kind"])
        if p.get("registration"):
            qs = qs.filter(registration_id=p["registration"])
        if p.get("payer"):
            qs = qs.filter(**{"payer_person_id": p["payer"]})
        if p.get("overdue") in ("1", "true"):
            qs = qs.filter(status__in=OPEN_INVOICE_STATUSES, due_date__lt=timezone.localdate())
        if p.get("search"):
            term = p["search"].strip()
            if selectors.looks_like_nid(term):  # a NID goes in a POST body, never in a URL (rule 2)
                raise BusinessRuleError.from_code("SEARCH_NID_USE_POST")
            qs = selectors.search_invoices(qs, term)
        return qs

    @extend_schema(
        request=InvoiceNidSearchSerializer, responses={200: InvoiceSerializer(many=True)}
    )
    @action(detail=False, methods=["post"], url_path="search", pagination_class=None)
    def search_by_nid(self, request: Request) -> Response:
        """Counter search by NID (X2.3): the number is in the body, matched by its keyed hash (a
        13-digit ``8801…`` is tried as a mobile number too)."""
        body = InvoiceNidSearchSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        qs = selectors.invoices_of_nid_or_mobile(self.get_queryset(), body.validated_data["nid"])
        if body.validated_data.get("status") == "OPEN":
            qs = qs.filter(status__in=OPEN_INVOICE_STATUSES)
        return Response(InvoiceSerializer(qs.order_by("-created_at")[:25], many=True).data)

    @extend_schema(request=InvoiceCreateSerializer, responses={201: InvoiceSerializer})
    def create(self, request: Request) -> Response:
        body = InvoiceCreateSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        d = body.validated_data
        payer = Person.objects.filter(pk=d["payer_person_id"]).first()
        if payer is None:
            raise NotFound()
        registration = None
        if d.get("registration_id"):
            visible = fleet_selectors.scope_vehicles(request.user, permission=REVENUE).values("pk")
            registration = Registration.objects.filter(
                pk=d["registration_id"], vehicle__in=visible
            ).first()
            if registration is None:
                raise NotFound()
        invoice = invoices.create_invoice(
            actor=request.user,
            kind=InvoiceKind.MANUAL,
            lines=[(line["code"], line["quantity"]) for line in d["lines"]],
            payer_person=payer,
            registration=registration,
            due_date=d.get("due_date"),
            note=d.get("note", ""),
            request=request,
        )
        return Response(
            InvoiceSerializer(selectors.invoice_queryset().get(pk=invoice.pk)).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(request=InvoiceCancelSerializer, responses={200: InvoiceSerializer})
    @action(detail=True, methods=["post"])
    def cancel(self, request: Request, pk: str) -> Response:
        body = InvoiceCancelSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        invoice = invoices.cancel_invoice_by_hand(
            actor=request.user,
            invoice=self.get_object(),
            reason=body.validated_data["reason"],
            request=request,
        )
        return Response(InvoiceSerializer(selectors.invoice_queryset().get(pk=invoice.pk)).data)

    @extend_schema(request=None, responses={200: InvoiceSerializer})
    @action(detail=True, methods=["post"], url_path="mock-pay")
    def mock_pay(self, request: Request, pk: str) -> Response:
        """Development payment (``PAYMENT_MODE=mock``). The counter may pay any invoice in its
        scope; an inspector only the fitness fee of a vehicle in theirs."""
        invoice = self.get_object()
        if settings.PAYMENT_MODE != "mock":
            raise NotFound()
        if user_has_permission(request.user, PAY_COUNTER):
            payees.assert_may_record(request.user, invoice)  # the payee's operators only (W3.1)
        elif invoice.kind != InvoiceKind.FITNESS:
            raise PermissionDenied()
        paid = invoices.mock_pay(actor=request.user, invoice_id=invoice.pk, request=request)
        return Response(InvoiceSerializer(selectors.invoice_queryset().get(pk=paid.pk)).data)

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], pagination_class=None)
    def pdf(self, request: Request, pk: str) -> Response:
        return Response(invoice_pdf_link(self.get_object(), actor=request.user, request=request))


# ------------------------------------------------------------------ Mushak-6.3 (R4.2)


class MushakViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """The Mushak-6.3 register of the zones the user may see (``finance.mushak_view``)."""

    permission_classes = [HasPermission]
    permission_map = {
        "list": mushak.VIEW,
        "retrieve": mushak.VIEW,
        "export": mushak.VIEW,
        "pdf": mushak.VIEW,
        "regenerate": mushak.CANCEL,
        "cancel": mushak.CANCEL,
    }
    serializer_class = MushakSerializer
    queryset = Mushak63.objects.all()

    def get_queryset(self) -> QuerySet[Mushak63]:
        params = {k: str(v) for k, v in self.request.query_params.items()}
        write = self.action in ("cancel", "regenerate")
        try:
            return mushak.register_queryset(
                self.request.user, params, permission=mushak.CANCEL if write else mushak.VIEW
            )
        except ValueError as exc:
            raise ValidationError({"detail": "dates must be YYYY-MM-DD."}) from exc

    @extend_schema(responses={(200, "text/csv"): bytes})
    @action(detail=False, methods=["get"], pagination_class=None)
    def export(self, request: Request) -> HttpResponse:
        """``?as=csv`` (default) or ``?as=xlsx``, with the same filters as the list."""
        qs = self.get_queryset()
        audit.record(
            actor=request.user,
            action=AuditAction.EXPORT,
            entity="finance.mushak63",
            entity_id="register",
            after={
                "rows": qs.count(),
                "filters": {
                    k: v
                    for k, v in request.query_params.items()
                    if k in ("date_from", "date_to", "fee", "zone", "status", "as")
                },
            },
            request=request,
        )
        if request.query_params.get("as") == "xlsx":
            resp = HttpResponse(
                mushak.export_xlsx(qs),
                content_type=("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
            )
            resp["Content-Disposition"] = 'attachment; filename="mushak63_register.xlsx"'
            return resp
        resp = HttpResponse(mushak.export_csv(qs), content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = 'attachment; filename="mushak63_register.csv"'
        return resp

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], pagination_class=None)
    def pdf(self, request: Request, pk: str) -> Response:
        return Response(mushak.pdf_link(self.get_object(), actor=request.user, request=request))

    @extend_schema(request=None, responses={200: MushakSerializer})
    @action(detail=True, methods=["post"])
    def regenerate(self, request: Request, pk: str) -> Response:
        """Make the PDF again with the settings now in force (same serial, same amounts)."""
        row = mushak.generate_pdf(self.get_object(), actor=request.user)
        audit.record(
            actor=request.user,
            action=AuditAction.UPDATE,
            entity="finance.mushak63",
            entity_id=row.pk,
            after={"regenerated": True, "serial": row.serial, "bin_set": bool(row.supplier_bin)},
            request=request,
        )
        return Response(MushakSerializer(self.get_queryset().get(pk=row.pk)).data)

    @extend_schema(request=MushakReasonSerializer, responses={200: MushakSerializer})
    @action(detail=True, methods=["post"])
    def cancel(self, request: Request, pk: str) -> Response:
        body = MushakReasonSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        row = mushak.cancel(
            actor=request.user,
            mushak=self.get_object(),
            reason=body.validated_data["reason"],
            request=request,
        )
        return Response(MushakSerializer(self.get_queryset().get(pk=row.pk)).data)


class VatSummaryView(APIView):
    """``GET /finance/vat-summary/?date_from=&date_to=&group=month|fy``: base, VAT, Tax, refunds and
    net VAT over the register, with a row per month (or fiscal year) and the VAT by fee type."""

    permission_classes = [HasPermission]
    permission_map = {"get": mushak.VIEW}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        p = request.query_params
        try:
            start = date.fromisoformat(p["date_from"]) if p.get("date_from") else None
            end = date.fromisoformat(p["date_to"]) if p.get("date_to") else None
        except ValueError as exc:
            raise ValidationError({"detail": "dates must be YYYY-MM-DD."}) from exc
        group = "fy" if p.get("group") == "fy" else "month"
        return Response(mushak.vat_summary(request.user, date_from=start, date_to=end, group=group))


class MushakSettingsView(APIView):
    """``GET/PUT /finance/mushak-settings/``: the DSCC BIN and the supplier name and address."""

    permission_classes = [HasPermission]
    permission_map = {"get": (VIEW, mushak.VIEW), "put": "finance.tax_manage"}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response({**mushak.get_settings(), "bin_pending": not mushak.get_settings()["bin"]})

    @extend_schema(request=MushakSettingsSerializer, responses={200: dict})
    def put(self, request: Request) -> Response:
        ser = MushakSettingsSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        cfg = mushak.save_settings(
            actor=request.user, data=dict(ser.validated_data), request=request
        )
        return Response({**cfg, "bin_pending": not cfg["bin"]})
