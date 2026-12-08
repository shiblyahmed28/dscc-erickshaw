"""Applications API (docs/API.md `workflow`): counter drafts, the wizard's lookups, and the
read-only application list/detail/timeline.

Drafts: ``application.create_counter`` (own drafts) or ``application.edit_draft`` (others' drafts in
scope). Applications: ``page.applications`` / ``application.view`` (zone scope, creator always).
Wizard lookups need only ``application.create_counter`` so a counter operator (who holds neither
``page.vehicles`` nor ``page.garages``) can finish the flow.
"""

from typing import Any, cast
from uuid import UUID

from django.db.models import Count, Q, QuerySet
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core import pii
from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import HasPermission
from apps.fleet import chassis_services
from apps.fleet import selectors as fleet_selectors
from apps.fleet import services as fleet_services
from apps.fleet.models import ApprovedModel
from apps.geo import selectors as geo_selectors
from apps.geo.models import OpZone, Ward
from apps.iam.models import User
from apps.iam.selectors import effective_access, has_permission
from apps.person import services as person_services

from . import (
    appeal_serializers,
    approval_selectors,
    approval_serializers,
    approvals,
    forms,
    selectors,
    serializers,
    services,
)
from .enums import (
    DRAFT_STATES,
    LIMIT_COUNTED_TYPES,
    SUBMITTED_OPEN_STATES,
    ApplicationState,
)
from .models import Application
from .throttles import ChassisLookupThrottle, NidCheckThrottle

CREATE = "application.create_counter"
EDIT = "application.edit_draft"
VIEW = ("page.applications", "application.view")
# the review screen opens one application: anyone with the approval inbox may (zone-scoped)
DETAIL = (*VIEW, "page.approvals")


def _user(request: Request) -> User:
    return cast(User, request.user)


class DraftViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [HasPermission]
    permission_map = {
        "list": (CREATE, EDIT),
        "retrieve": (CREATE, EDIT),
        "create": CREATE,
        "save_step": (CREATE, EDIT),
        "basic": (CREATE, EDIT),
        "sell": ("payment.record_counter",),
        "legacy": ("form.mark_legacy_paid",),
        "submit": (CREATE, EDIT),
        "withdraw": (CREATE, EDIT),
    }
    serializer_class = serializers.DraftSerializer
    pagination_class = None

    def get_queryset(self) -> QuerySet[Application]:
        user = _user(self.request)
        qs = selectors.my_drafts(user)
        mine_only = self.action == "list" and self.request.query_params.get("mine") in {"1", "true"}
        if not mine_only and effective_access(user).has(EDIT):
            others = selectors.scope_applications(user, EDIT).filter(state__in=DRAFT_STATES)
            qs = qs | others
        if self.action == "list":
            # a submitted request waiting for its fee is not a draft; it can still be opened by
            # its id here, which is how it is withdrawn
            qs = qs.exclude(submitted_at__isnull=False)
        return qs.distinct().order_by("-updated_at")

    @extend_schema(
        request=serializers.DraftCreateSerializer, responses={201: serializers.DraftSerializer}
    )
    def create(self, request: Request) -> Response:
        ser = serializers.DraftCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        app = services.start_draft(
            actor=_user(request),
            type=ser.validated_data["type"],
            basic=dict(ser.validated_data["basic"]),
            request=request,
        )
        return Response(
            serializers.DraftSerializer(app, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(
        request=serializers.BasicDetailsSerializer, responses=serializers.DraftSerializer
    )
    @action(detail=True, methods=["put"])
    def basic(self, request: Request, pk: str) -> Response:
        """Change the basic details of a draft or a bought form."""
        ser = serializers.BasicDetailsSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        app = forms.update_basic(
            actor=_user(request),
            application=self.get_object(),
            basic=dict(ser.validated_data),
            request=request,
        )
        return Response(serializers.DraftSerializer(app, context={"request": request}).data)

    @extend_schema(request=serializers.SellFormSerializer, responses=serializers.DraftSerializer)
    @action(detail=True, methods=["post"])
    def sell(self, request: Request, pk: str) -> Response:
        """The counter takes the form fee (cash or pay order); the number is issued."""
        ser = serializers.SellFormSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data
        order = dict(data["pay_order"]) if "pay_order" in data else None
        app = forms.sell_at_counter(
            actor=_user(request),
            application=self.get_object(),
            method=data["method"],
            receipt_no=data.get("receipt_no", ""),
            pay_order=order,
            request=request,
        )
        return Response(serializers.DraftSerializer(app, context={"request": request}).data)

    @extend_schema(
        request=serializers.LegacyFormSerializer,
        responses={201: serializers.DraftSerializer},
    )
    @action(detail=False, methods=["post"])
    def legacy(self, request: Request) -> Response:
        """A paper form sold before the system: number, remark and flag, no money."""
        ser = serializers.LegacyFormSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        app = forms.mark_legacy_paid(
            actor=_user(request),
            type=ser.validated_data["type"],
            basic=dict(ser.validated_data["basic"]),
            remark=ser.validated_data["remark"],
            request=request,
        )
        return Response(
            serializers.DraftSerializer(app, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(request=dict, responses={200: dict})
    @action(detail=True, methods=["put"], url_path=r"steps/(?P<step>[a-z_]+)")
    def save_step(self, request: Request, pk: str, step: str) -> Response:
        app, result = services.save_step(
            actor=_user(request),
            application=self.get_object(),
            step=step,
            data=dict(request.data) if hasattr(request.data, "items") else {},
            request=request,
        )
        fresh = self.get_queryset().get(pk=app.pk)
        body = serializers.DraftSerializer(fresh, context={"request": request}).data
        return Response(
            {
                "step": step,
                "data": serializers.clean_form_data(result.data),
                "valid": result.valid,
                "errors": result.errors,
                "warnings": result.warnings,
                "flags": app.flags,
                "draft": body,
            }
        )

    @extend_schema(request=None, responses=serializers.ApplicationDetailSerializer)
    @action(detail=True, methods=["post"])
    def submit(self, request: Request, pk: str) -> Response:
        app = services.submit_application(
            actor=_user(request), application=self.get_object(), request=request
        )
        fresh = selectors.application_queryset().get(pk=app.pk)
        return Response(
            serializers.ApplicationDetailSerializer(fresh, context={"request": request}).data
        )

    @extend_schema(request=serializers.WithdrawSerializer, responses=serializers.DraftSerializer)
    @action(detail=True, methods=["post"])
    def withdraw(self, request: Request, pk: str) -> Response:
        ser = serializers.WithdrawSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        app = services.withdraw_draft(
            actor=_user(request),
            application=self.get_object(),
            reason=ser.validated_data["reason"],
            request=request,
        )
        return Response(serializers.DraftSerializer(app, context={"request": request}).data)


class ApplicationViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [HasPermission]
    permission_map = {
        "list": VIEW,
        "retrieve": DETAIL,
        "timeline": DETAIL,
        "workflow": DETAIL,
        "tracker": DETAIL,
        "verify_document": "approval.act",
        "verify_nid": "person.verify_nid",
        "nid_check": "person.nid_verify",
        "verify_link": "approval.act",
        "registration_area": "approval.act",
        "change_garage": "application.change_garage",
        "garage_options": "application.change_garage",
        "recheck": "approval.act",
        "answer": CREATE,
        "resubmit": CREATE,
        "add_document": CREATE,
        "retry_issuance": "registration.issue_documents",
        "rejection_letter": DETAIL,
        "form1": DETAIL,
        "file_appeal": CREATE,
        "regenerate_rejection_letter": "registration.reject",
    }

    def get_serializer_class(self) -> Any:
        return (
            serializers.ApplicationListSerializer
            if self.action == "list"
            else serializers.ApplicationDetailSerializer
        )

    def get_queryset(self) -> QuerySet[Application]:
        user = _user(self.request)
        access = effective_access(user)
        codes = VIEW if self.action == "list" else DETAIL
        held = [c for c in codes if access.has(c)] or [codes[0]]
        qs: QuerySet[Application] = selectors.application_queryset().none()
        for code in held:
            qs = qs | selectors.scope_applications(user, code)
        # drafts have their own endpoints; a submitted request that waits for its fee is listed
        qs = qs.exclude(state=ApplicationState.DRAFT, submitted_at__isnull=True)
        if self.action == "list":
            p = self.request.query_params
            qs = selectors.application_search(
                qs,
                q=p.get("q", ""),
                state=p.get("state", ""),
                type=p.get("type", ""),
                zone=p.get("zone", ""),
                flags=p.get("flags", ""),
                date_from=p.get("date_from", ""),
                date_to=p.get("date_to", ""),
            )
        return qs.distinct()

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], url_path="form1", pagination_class=None)
    def form1(self, request: Request, pk: str) -> Response:
        """A 5-minute link to the Form-1 PDF (Schedule I) of a submitted application."""
        from . import form1 as form1_pdf

        app = self.get_object()
        if app.submitted_at is None:
            raise BusinessRuleError(
                "FILE_NOT_FOUND",
                "ফরম-১ এখনও জমা হয়নি।",
                "Form-1 has not been submitted yet.",
                status=404,
            )
        return Response(form1_pdf.link(app, actor=_user(request), request=request))

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], url_path="rejection-letter", pagination_class=None)
    def rejection_letter(self, request: Request, pk: str) -> Response:
        """A 5-minute link to the rejection letter PDF (also for printing at the counter)."""
        from apps.core import storage

        app = self.get_object()
        file = app.rejection_letter_file
        if file is None:
            raise BusinessRuleError(
                "FILE_NOT_FOUND",
                "প্রত্যাখ্যানের নোটিশ এখনও তৈরি হয়নি।",
                "The rejection letter has not been made yet.",
                status=404,
            )
        url, expires = storage.presign_get(file.object_key, file.original_name)
        return Response({"url": url, "expires_at": expires.isoformat()})

    @extend_schema(
        request=appeal_serializers.FileAppealSerializer,
        responses={201: appeal_serializers.AppealSerializer},
    )
    @action(detail=True, methods=["post"], url_path="appeal")
    def file_appeal(self, request: Request, pk: str) -> Response:
        """Counter staff file an appeal on behalf of the rejected applicant."""
        from . import appeals

        body = appeal_serializers.FileAppealSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        appeal = appeals.file_appeal(
            actor=_user(request),
            application=self.get_object(),
            grounds=body.validated_data["grounds"],
            file_ids=body.validated_data["file_ids"],
            request=request,
        )
        return Response(
            appeal_serializers.AppealSerializer(appeal, context={"request": request}).data,
            status=201,
        )

    @extend_schema(request=None, responses=serializers.ApplicationDetailSerializer)
    @action(detail=True, methods=["post"], url_path="regenerate-rejection-letter")
    def regenerate_rejection_letter(self, request: Request, pk: str) -> Response:
        from . import rejection

        app = self.get_object()
        if app.state not in ("REJECTED", "APPEALED"):
            raise BusinessRuleError.from_code("LETTER_NOT_REJECTED")
        rejection.generate_rejection_letter(app.pk, actor=_user(request))
        fresh = selectors.application_queryset().get(pk=app.pk)
        return Response(
            serializers.ApplicationDetailSerializer(fresh, context={"request": request}).data
        )

    @extend_schema(request=None, responses=serializers.ApplicationDetailSerializer)
    @action(detail=True, methods=["post"], url_path="retry-issuance")
    def retry_issuance(self, request: Request, pk: str) -> Response:
        """Issue the registration of an APPROVED application again (after an issuance failure).
        Idempotent: an application that is already ISSUED returns unchanged."""
        from . import issuance

        app = self.get_object()
        issuance.issue_registration(application_id=app.pk, actor=_user(request))
        fresh = selectors.application_queryset().get(pk=app.pk)
        return Response(
            serializers.ApplicationDetailSerializer(fresh, context={"request": request}).data
        )

    @extend_schema(responses=serializers.EventSerializer(many=True))
    @action(detail=True, methods=["get"], pagination_class=None)
    def timeline(self, request: Request, pk: str) -> Response:
        rows = self.get_object().events.select_related("actor")
        return Response(serializers.EventSerializer(rows, many=True).data)

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], pagination_class=None)
    def workflow(self, request: Request, pk: str) -> Response:
        """Steps with their tasks, clarifications and the restart point, for the progress view."""
        return Response(approval_selectors.progress(self.get_object()))

    @extend_schema(responses={200: serializers.TrackerSerializer})
    @action(detail=True, methods=["get"], pagination_class=None)
    def tracker(self, request: Request, pk: str) -> Response:
        """W5.1: stages, status history (who and why), the 30-day clock and the checks."""
        from . import tracker

        return Response(tracker.build(self.get_object(), for_citizen=False))

    def _acting(self, request: Request, app: Application) -> None:
        """Verifying documents, the NID or the citizen link belongs to whoever may act on an open
        DSCC task of this application; a police stage does not give it (ADR-X88)."""
        if approval_selectors.verifying_task_for(_user(request), app) is None:
            raise PermissionDenied()

    @extend_schema(request=approval_serializers.DocumentVerifySerializer, responses={200: dict})
    @action(detail=True, methods=["post"], url_path=r"documents/(?P<doc_id>[0-9a-f-]{36})/verify")
    def verify_document(self, request: Request, pk: str, doc_id: str) -> Response:
        app = self.get_object()
        self._acting(request, app)
        body = approval_serializers.DocumentVerifySerializer(data=request.data)
        body.is_valid(raise_exception=True)
        doc = app.documents.filter(pk=doc_id).first()
        if doc is None:
            raise NotFound()
        row = approvals.verify_document(
            actor=_user(request),
            application=app,
            document=doc,
            status=body.validated_data["status"],
            remarks=body.validated_data["remarks"],
            request=request,
        )
        return Response(serializers.DocumentSerializer(row).data)

    @extend_schema(request=approval_serializers.GarageChangeSerializer, responses={200: dict})
    @action(detail=True, methods=["post"], url_path="garage")
    def change_garage(self, request: Request, pk: str) -> Response:
        """W7.1: the verification officer picks another approved garage (the zone follows it)."""
        from . import garage_change

        app = self.get_object()
        self._acting(request, app)
        body = approval_serializers.GarageChangeSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        done = garage_change.change_garage(
            actor=_user(request),
            application=app,
            garage_id=body.validated_data["garage"],
            reason=body.validated_data["reason"],
            request=request,
        )
        return Response(
            {"op_zone": str(done.op_zone_id), "garage": str(body.validated_data["garage"])}
        )

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], url_path="garage-options", pagination_class=None)
    def garage_options(self, request: Request, pk: str) -> Response:
        """W7.1: the approved garages the verification officer may pick from."""
        app = self.get_object()
        self._acting(request, app)
        rows = geo_selectors.pickable_garages()
        term = request.query_params.get("q", "").strip()
        if term:  # the list is cut at 500: search by number or name
            rows = rows.filter(
                Q(garage_no__icontains=term)
                | Q(name_bn__icontains=term)
                | Q(name_en__icontains=term)
            )
        return Response(
            [
                {
                    "id": str(g.pk),
                    "garage_no": g.garage_no,
                    "name_bn": g.name_bn,
                    "name_en": g.name_en,
                    "ward_number": g.ward.number,
                    "zone_code": g.ward.op_zone.code,
                    "zone_colour": g.ward.op_zone.colour_hex,
                    # X7.3: the licence's number and last day — the officers read the licence
                    # number where the old approval number would have been
                    "licence_no": g.licence_no,
                    "licence_valid_to": g.licence_valid_to,
                }
                for g in rows[:500]
            ]
        )

    @extend_schema(request=None, responses={200: dict})
    @action(detail=True, methods=["post"], url_path="recheck")
    def recheck(self, request: Request, pk: str) -> Response:
        """W7.1: run the automatic checks again (they were last run at submit)."""
        from . import checks

        app = self.get_object()
        self._acting(request, app)
        checks.run_all(app, actor=_user(request))
        return Response({"checks": checks.results_of(app)})

    @extend_schema(request=None, responses={200: dict})
    @action(detail=True, methods=["post"], url_path="verify-nid")
    def verify_nid(self, request: Request, pk: str) -> Response:
        app = self.get_object()
        self._acting(request, app)
        if app.applicant_person is None:
            raise NotFound()
        person = person_services.verify_nid(
            actor=_user(request), person=app.applicant_person, request=request
        )
        return Response({"nid_verify_status": person.nid_verify_status})

    @extend_schema(request=None, responses={200: dict})
    @action(detail=True, methods=["post"], url_path="nid-check")
    def nid_check(self, request: Request, pk: str) -> Response:
        """ "Verify NID" for the applicant of this application (advisory, R3.3)."""
        app = self.get_object()
        if app.applicant_person is None:
            raise NotFound()
        return Response(
            person_services.check_nid(
                actor=_user(request),
                person=app.applicant_person,
                application_id=app.pk,
                request=request,
            )
        )

    @extend_schema(request=serializers.RegistrationAreaSerializer, responses={200: dict})
    @action(detail=True, methods=["post"], url_path="registration-area")
    def registration_area(self, request: Request, pk: str) -> Response:
        """The reviewing officer corrects the owner's registration area (audited, with a reason)."""
        app = self.get_object()
        self._acting(request, app)
        body = serializers.RegistrationAreaSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        done = services.correct_registration_area(
            actor=_user(request),
            application=app,
            area_id=body.validated_data["area"],
            ward_id=body.validated_data.get("ward"),
            reason=body.validated_data["reason"],
            request=request,
        )
        return Response(
            {
                "registration_area": str(done.registration_area_id),
                "registration_ward": str(done.registration_ward_id),
                "op_zone": str(done.op_zone_id),
                "registration_ward_overridden": done.registration_ward_overridden,
            }
        )

    @extend_schema(request=None, responses={200: dict})
    @action(detail=True, methods=["post"], url_path="verify-link")
    def verify_link(self, request: Request, pk: str) -> Response:
        app = self.get_object()
        self._acting(request, app)
        account = approvals.verify_citizen_link(
            actor=_user(request), application=app, request=request
        )
        return Response({"person_link_verified": account.person_link_verified})

    @extend_schema(request=approval_serializers.AnswerSerializer, responses={200: dict})
    @action(
        detail=True,
        methods=["post"],
        url_path=r"clarifications/(?P<cid>[0-9a-f-]{36})/answer",
    )
    def answer(self, request: Request, pk: str, cid: str) -> Response:
        """The counter answers on behalf of an applicant who came in person."""
        app = self.get_object()
        body = approval_serializers.AnswerSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        item = app.clarifications.filter(pk=cid, answered_at__isnull=True).first()
        if item is None:
            raise BusinessRuleError.from_code("CLARIFICATION_NOT_FOUND")
        done = approvals.answer_clarification(
            actor=_user(request),
            clarification=item,
            answer=body.validated_data["answer"],
            file_ids=body.validated_data["file_ids"],
            request=request,
        )
        return Response(approval_serializers.ClarificationSerializer(done).data)

    @extend_schema(request=approval_serializers.NoteSerializer, responses={200: dict})
    @action(detail=True, methods=["post"])
    def resubmit(self, request: Request, pk: str) -> Response:
        body = approval_serializers.NoteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        app = approvals.resubmit(
            actor=_user(request),
            application=self.get_object(),
            note=body.validated_data["note"],
            request=request,
        )
        return Response({"id": str(app.pk), "state": app.state})

    @extend_schema(request=approval_serializers.AddDocumentSerializer, responses={201: dict})
    @action(detail=True, methods=["post"], url_path="documents")
    def add_document(self, request: Request, pk: str) -> Response:
        body = approval_serializers.AddDocumentSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        row = approvals.add_document(
            actor=_user(request),
            application=self.get_object(),
            doc_type=body.validated_data["doc_type"],
            file_id=body.validated_data["file_id"],
            subtype=body.validated_data["subtype"],
        )
        return Response(serializers.DocumentSerializer(row).data, status=status.HTTP_201_CREATED)


# ------------------------------------------------------------------ wizard lookups


class _WizardView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"get": CREATE}


class WizardZonesView(_WizardView):
    """Operating zones with colour, quota and how many open applications use it."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        used = dict(
            Application.objects.filter(
                state__in=SUBMITTED_OPEN_STATES,
                op_zone__isnull=False,
                type__in=LIMIT_COUNTED_TYPES,  # the same allowlist as the quota check (X1.1)
            )
            .values("op_zone")
            .annotate(n=Count("id"))
            .values_list("op_zone", "n")
        )
        rows = OpZone.objects.filter(is_active=True).order_by("code")
        return Response(
            [
                {
                    "id": str(z.pk),
                    "code": z.code,
                    "area_code_bn": z.area_code_bn,
                    "area_code_en": z.area_code_en,
                    "name_bn": z.name_bn,
                    "name_en": z.name_en,
                    "colour_hex": z.colour_hex,
                    "colour_name_bn": z.colour_name_bn,
                    "colour_name_en": z.colour_name_en,
                    "quota": z.quota,
                    "used": used.get(z.pk, 0),
                    "is_sample": z.is_sample,
                }
                for z in rows
            ]
        )


class WizardGaragesView(_WizardView):
    """Garages an application can be linked to (approved, with a free place), with their pin."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        rows = geo_selectors.pickable_garages()
        return Response(
            [
                {
                    "id": str(g.pk),
                    "garage_no": g.garage_no,
                    "name_bn": g.name_bn,
                    "name_en": g.name_en,
                    "ward_number": g.ward.number,
                    "op_zone_code": g.ward.op_zone.code,
                    "colour_hex": g.ward.op_zone.colour_hex,
                    "lon": round(float(g.location.x), 6),
                    "lat": round(float(g.location.y), 6),
                    "has_charging": g.has_charging,
                    "is_sample": g.is_sample,
                    "status": g.status,  # officers see it; the list holds approved garages only
                    "capacity": g.capacity,
                    "free_places": geo_selectors.free_places(g),
                    # X7.3: the licence's number and last day, so the counter operator sees
                    # which garage is licensed
                    "licence_no": g.licence_no,
                    "licence_valid_to": g.licence_valid_to,
                }
                for g in rows
            ]
        )


class WizardModelsView(_WizardView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        rows = ApprovedModel.objects.filter(status="APPROVED").select_related("manufacturer")
        return Response(
            [
                {
                    "id": str(m.pk),
                    "manufacturer": str(m.manufacturer_id),
                    "manufacturer_name_bn": m.manufacturer.name_bn,
                    "manufacturer_name_en": m.manufacturer.name_en,
                    "model_name": m.model_name,
                    "passenger_capacity": m.passenger_capacity,
                    "is_sample": m.is_sample,
                }
                for m in rows
            ]
        )


class WizardWardsView(_WizardView):
    """Ward outlines for the garage map (number and zone colour only)."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response(geo_selectors.wards_geojson(Ward.objects.filter(is_active=True)))


def _is_uuid(value: Any) -> bool:
    try:
        UUID(str(value))
    except ValueError, TypeError:
        return False
    return True


class WizardChassisView(_WizardView):
    """The counter's chassis search (R3.2): four or more characters of a chassis or motor number.
    Every match comes back with whether it can be picked, why not and its full status (approved,
    sold, buyer, registered, frozen; X2.2); nothing else of the master is listed. Citizens use
    ``POST /citizen/chassis/`` instead."""

    throttle_classes = [ChassisLookupThrottle]

    @extend_schema(
        parameters=[OpenApiParameter("q", str), OpenApiParameter("application", str)],
        responses={200: dict},
    )
    def get(self, request: Request) -> Response:
        # the application id only lets that application keep the chassis it already holds, so it
        # counts only when it is the caller's own
        raw = request.query_params.get("application")
        mine = (
            Application.objects.filter(pk=raw, created_by_id=request.user.pk).first()
            if raw and _is_uuid(raw)
            else None
        )
        return Response(
            {
                "results": chassis_services.lookup_for_application(
                    request.query_params.get("q", ""),
                    application_id=mine.pk if mine else None,
                ),
                "fields_editable": chassis_services.fields_editable(),
            }
        )


class WizardNidCheckView(_WizardView):
    """ "Verify NID" on the counter's person step, before the person exists (R3.3): what was typed
    is compared with the NID service and nothing is stored."""

    throttle_classes = [NidCheckThrottle]
    permission_map = {"post": "person.nid_verify"}

    @extend_schema(request=serializers.NidCheckValuesSerializer, responses={200: dict})
    def post(self, request: Request) -> Response:
        body = serializers.NidCheckValuesSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = dict(body.validated_data)
        return Response(person_services.check_values(nid=data.pop("nid"), fields=data))


def _may_see_owner_nids(user: Any) -> bool:
    """The owner's NID shows only to staff who may open the owner or driver pages (X2.1 review)."""
    return has_permission(user, "page.owners") or has_permission(user, "page.drivers")


class WizardVehiclesView(_WizardView):
    """Vehicles matching a chassis number, shown by their owner's name and NID (staff only)."""

    @extend_schema(parameters=[OpenApiParameter("chassis_no", str)], responses={200: dict})
    def get(self, request: Request) -> Response:
        term = fleet_services.normalise_serial(request.query_params.get("chassis_no", ""))
        if len(term) < 3:
            return Response([])
        show_nid = _may_see_owner_nids(request.user)
        out = []
        for vehicle in fleet_selectors.vehicle_queryset().filter(chassis_no__contains=term)[:10]:
            owner = fleet_selectors.current_owner(vehicle)
            out.append(
                {
                    "id": str(vehicle.pk),
                    "chassis_no": vehicle.chassis_no,
                    "motor_no": vehicle.motor_no,
                    "status": vehicle.status,
                    "capacity": vehicle.passenger_capacity,
                    "owner_name_bn": owner.person.name_bn if owner else "",
                    "owner_name_en": owner.person.name_en if owner else "",
                    "owner_nid": pii.plain_nid(owner.person) if owner and show_nid else "",
                }
            )
        return Response(out)
