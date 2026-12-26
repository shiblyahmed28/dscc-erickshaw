"""Citizen-facing API (``/api/v1/citizen/``): citizen tokens only, and every object lookup goes
through ``selectors`` so another citizen's data is a 404 (docs/SECURITY.md §3)."""

import uuid
from typing import Any, cast

from django.conf import settings
from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.parsers import MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.compliance import selectors as compliance
from apps.compliance import services as compliance_services
from apps.core import audit, files, settings_store, storage
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import IsCitizenUser
from apps.core.serializers import FileSerializer
from apps.geo import selectors as geo_selectors
from apps.iam.models import User
from apps.licensing import views as licensing_views
from apps.person.models import Person
from apps.ride import onboarding
from apps.ride.account_serializers import RideOwnerLinkSerializer
from apps.workflow import views as workflow_views
from apps.workflow.models import Application
from apps.workflow.serializers import TrackerSerializer

from . import (
    home,
    mine,
    my_applications,
    my_files,
    my_form,
    my_licence_form,
    selectors,
    serializers,
    services,
)
from .throttles import (
    ChassisLookupIPThrottle,
    ChassisLookupUserThrottle,
    CitizenNidTryThrottle,
    CitizenStepThrottle,
    DraftCreateThrottle,
    ProfileLinkThrottle,
    UploadThrottle,
    VehicleRequestThrottle,
)


def _user(request: Request) -> User:
    return cast(User, request.user)


def _app(request: Request, pk: str) -> Application:
    app = selectors.get_application(_user(request), pk)
    if app is None:
        raise NotFound()
    return app


def _appealable_app(request: Request, pk: str) -> Application:
    """The citizen's own application for the appeal and the letters — licence ones included
    (X9.1 H.4 (5), ADR-X74). A rejected licence application is appealed the same way."""
    app = selectors.get_appealable_application(_user(request), pk)
    if app is None:
        raise NotFound()
    return app


def _draft(request: Request, pk: str) -> Application:
    app = selectors.get_draft(_user(request), pk)
    if app is None:
        raise NotFound()
    return app


def _out(request: Request, app: Application) -> dict[str, Any]:
    fresh = selectors.my_applications(_user(request)).get(pk=app.pk)
    data: dict[str, Any] = serializers.CitizenApplicationSerializer(
        fresh, context={"request": request}
    ).data
    return data


class _CitizenView(APIView):
    permission_classes = [IsCitizenUser]


class MeView(_CitizenView):
    """``GET /citizen/me/``: the account and, once set up, the person it is linked to."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        user = _user(request)
        person = Person.objects.filter(pk=user.person_id).first() if user.person_id else None
        return Response(
            {
                "id": str(user.pk),
                "email": user.email,
                "full_name_bn": user.full_name_bn,
                "full_name_en": user.full_name_en,
                "profile_complete": person is not None,
                "link_verified": user.person_link_verified,
                "identity_locked": services.identity_locked(user),
                "profile": serializers.ProfileSerializer(person).data if person else None,
            }
        )


class ProfileView(_CitizenView):
    """``PUT``: first setup (create or link by NID). ``PATCH``: contact details, and identity
    details until the first application is submitted."""

    def get_throttles(self) -> list[Any]:
        extra = [ProfileLinkThrottle()] if self.request.method == "PUT" else []
        return [*extra, *super().get_throttles()]  # the default limits always apply (X1.1)

    @extend_schema(
        request=serializers.LinkProfileSerializer, responses={201: serializers.ProfileSerializer}
    )
    def put(self, request: Request) -> Response:
        ser = serializers.LinkProfileSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = dict(ser.validated_data)
        person = services.link_or_create_person(
            user=_user(request), nid=data.pop("nid"), data=data, request=request
        )
        return Response(serializers.ProfileSerializer(person).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        request=serializers.ContactSerializer, responses={200: serializers.ProfileSerializer}
    )
    def patch(self, request: Request) -> Response:
        ser = serializers.ContactSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        person = services.update_profile(
            user=_user(request), data=dict(ser.validated_data), request=request
        )
        return Response(serializers.ProfileSerializer(person).data)


class ApplicationListView(_CitizenView):
    def get_throttles(self) -> list[Any]:
        extra = [DraftCreateThrottle()] if self.request.method == "POST" else []
        return [*extra, *super().get_throttles()]

    @extend_schema(responses=serializers.CitizenApplicationListSerializer(many=True))
    def get(self, request: Request) -> Response:
        qs = selectors.my_applications(_user(request))
        return Response(serializers.CitizenApplicationListSerializer(qs, many=True).data)

    @extend_schema(
        request=serializers.DraftCreateSerializer,
        responses={201: serializers.CitizenApplicationSerializer},
    )
    def post(self, request: Request) -> Response:
        ser = serializers.DraftCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        app = services.start_online_draft(
            user=_user(request),
            type=ser.validated_data["type"],
            basic=ser.validated_data.get("basic"),
            request=request,
        )
        return Response(_out(request, app), status=status.HTTP_201_CREATED)


class ApplicationDetailView(_CitizenView):
    @extend_schema(responses={200: serializers.CitizenApplicationSerializer})
    def get(self, request: Request, pk: str) -> Response:
        return Response(_out(request, _app(request, pk)))


class StepView(_CitizenView):
    throttle_classes = [CitizenStepThrottle, CitizenNidTryThrottle]

    @extend_schema(request=dict, responses={200: dict})
    def put(self, request: Request, pk: str, step: str) -> Response:
        app, result = services.save_online_step(
            user=_user(request),
            application=_draft(request, pk),
            step=step,
            data=dict(request.data) if hasattr(request.data, "items") else {},
            request=request,
        )
        return Response(
            {
                "step": step,
                "valid": result.valid,
                "errors": result.errors,
                "warnings": serializers.citizen_warnings(result.warnings),
                "application": _out(request, app),
            }
        )


class BasicView(_CitizenView):
    """``PUT …/basic/``: change the basic details of a draft or a bought form (W5.2)."""

    @extend_schema(
        request=serializers.BasicDetailsSerializer,
        responses={200: serializers.CitizenApplicationSerializer},
    )
    def put(self, request: Request, pk: str) -> Response:
        ser = serializers.BasicDetailsSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        app = services.update_basic(
            user=_user(request),
            application=_draft(request, pk),
            basic=ser.validated_data,
            request=request,
        )
        return Response(_out(request, app))


class ConfirmView(_CitizenView):
    """``POST …/submit/``: submit Form-1 of a bought form (the fitness and registration fees come
    later, each at its own stage)."""

    throttle_classes = [CitizenStepThrottle]

    @extend_schema(request=None, responses={200: serializers.CitizenApplicationSerializer})
    def post(self, request: Request, pk: str) -> Response:
        app = services.confirm_online(
            user=_user(request), application=_draft(request, pk), request=request
        )
        return Response(_out(request, app))


class MockPayView(_CitizenView):
    """``POST …/mock-pay-form-fee/``: only exists while ``PAYMENT_MODE=mock`` (404 otherwise)."""

    @extend_schema(request=None, responses={200: serializers.CitizenApplicationSerializer})
    def post(self, request: Request, pk: str) -> Response:
        if settings.PAYMENT_MODE != "mock":
            raise NotFound()
        app = services.mock_pay_form_fee(
            user=_user(request), application=_app(request, pk), request=request
        )
        return Response(_out(request, app))


class WithdrawView(_CitizenView):
    @extend_schema(
        request=serializers.WithdrawSerializer,
        responses={200: serializers.CitizenApplicationSerializer},
    )
    def post(self, request: Request, pk: str) -> Response:
        ser = serializers.WithdrawSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        app = services.withdraw(
            user=_user(request),
            application=_app(request, pk),
            reason=ser.validated_data["reason"],
            request=request,
        )
        return Response(_out(request, app))


class ClarificationAnswerView(_CitizenView):
    """``POST …/clarifications/{cid}/answer/``: the answer, with files the citizen uploaded."""

    @extend_schema(
        request=serializers.ClarificationAnswerSerializer,
        responses={200: serializers.CitizenApplicationSerializer},
    )
    def post(self, request: Request, pk: str, cid: str) -> Response:
        body = serializers.ClarificationAnswerSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        app = _app(request, pk)
        services.answer_clarification(
            user=_user(request),
            application=app,
            clarification_id=cid,
            answer=body.validated_data["answer"],
            file_ids=body.validated_data["file_ids"],
            request=request,
        )
        return Response(_out(request, app))


class AddDocumentView(_CitizenView):
    """``POST …/documents/``: a document added after the office returned the application."""

    @extend_schema(
        request=serializers.AddDocumentSerializer,
        responses={200: serializers.CitizenApplicationSerializer},
    )
    def post(self, request: Request, pk: str) -> Response:
        body = serializers.AddDocumentSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        app = _app(request, pk)
        services.add_document(
            user=_user(request),
            application=app,
            doc_type=body.validated_data["doc_type"],
            file_id=body.validated_data["file_id"],
            subtype=body.validated_data["subtype"],
        )
        return Response(_out(request, app))


class ResubmitView(_CitizenView):
    """``POST …/resubmit/``: back to the office; work restarts at the step that returned it."""

    @extend_schema(
        request=serializers.ResubmitSerializer,
        responses={200: serializers.CitizenApplicationSerializer},
    )
    def post(self, request: Request, pk: str) -> Response:
        body = serializers.ResubmitSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        app = services.resubmit(
            user=_user(request),
            application=_app(request, pk),
            note=body.validated_data["note"],
            request=request,
        )
        return Response(_out(request, app))


class Form1View(_CitizenView):
    """``GET /citizen/applications/{id}/form1/``: a 5-minute link to the citizen's own Form-1
    PDF once it is submitted."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request, pk: str) -> Response:
        from apps.workflow import form1 as form1_pdf

        app = _app(request, pk)
        if app.submitted_at is None:
            raise NotFound()
        return Response(form1_pdf.link(app, actor=_user(request), request=request))


class ActionsView(_CitizenView):
    """``GET /citizen/actions/``: what is waiting for the citizen, for the dashboard card (X9.4)."""

    @extend_schema(responses=serializers.ActionItemSerializer(many=True))
    def get(self, request: Request) -> Response:
        items = [
            {
                "id": app.pk,
                "application_no": app.application_no,
                "type": app.type,
                "state": app.state,
                "next_step": step,
            }
            for app, step in selectors.needs_action(_user(request))
        ]
        return Response(serializers.ActionItemSerializer(items, many=True).data)


class HomeView(_CitizenView):
    """``GET /citizen/home/`` (M3.1): the mobile app's home screen in one answer."""

    @extend_schema(responses=serializers.CitizenHomeSerializer)
    def get(self, request: Request) -> Response:
        return Response(serializers.CitizenHomeSerializer(home.build(_user(request))).data)


class MyApplicationsView(_CitizenView):
    """``GET /citizen/my-applications/`` (M3.2): every application, licences included."""

    @extend_schema(responses=serializers.MyApplicationSerializer(many=True))
    def get(self, request: Request) -> Response:
        rows = my_applications.rows(_user(request))
        return Response(serializers.MyApplicationSerializer(rows, many=True).data)


class MyApplicationView(_CitizenView):
    """``GET /citizen/my-applications/{id}/`` (M3.2): the app's page of one application, with what
    the citizen may do now."""

    @extend_schema(responses=serializers.MyApplicationDetailSerializer)
    def get(self, request: Request, pk: str) -> Response:
        body = my_applications.detail(_appealable_app(request, pk), _user(request))
        return Response(serializers.MyApplicationDetailSerializer(body).data)


class MyApplicationBookingView(_CitizenView):
    """``GET /citizen/my-applications/{id}/booking/`` (M3.2): the inspection time and what may be
    asked for. Asking and cancelling are ``/citizen/applications/{id}/booking/``."""

    @extend_schema(responses=serializers.MyBookingSerializer)
    def get(self, request: Request, pk: str) -> Response:
        body = my_applications.booking(_app(request, pk))
        return Response(serializers.MyBookingSerializer(body).data)


class MyFormView(_CitizenView):
    """``GET /citizen/my-applications/{id}/form/`` (M4.1): the registration form of a draft: its
    steps, the first one to do, what was saved, the papers wanted. 404 once it is submitted."""

    @extend_schema(responses=serializers.MyFormSerializer)
    def get(self, request: Request, pk: str) -> Response:
        body = my_form.build(_draft(request, pk))
        return Response(serializers.MyFormSerializer(body).data)


class MyLicenceFormView(_CitizenView):
    """``GET /citizen/my-licence-forms/{id}/`` (M4.2): a driving or garage licence form still to
    fill or to correct, part by part. 404 for any other application, as for an unknown one."""

    @extend_schema(responses=serializers.MyLicenceFormSerializer)
    def get(self, request: Request, pk: str) -> Response:
        app = _appealable_app(request, pk)
        if not my_licence_form.has_form(app):
            raise NotFound()
        return Response(serializers.MyLicenceFormSerializer(my_licence_form.build(app)).data)


class TimelineView(_CitizenView):
    @extend_schema(responses=serializers.TimelineEntrySerializer(many=True))
    def get(self, request: Request, pk: str) -> Response:
        app = _app(request, pk)
        items = selectors.citizen_timeline(app, _user(request))
        return Response(serializers.TimelineEntrySerializer(items, many=True).data)


class TrackerView(_CitizenView):
    """``GET …/tracker/``: the citizen's step tracker (W5.1): stages, dates, the next action."""

    @extend_schema(responses={200: TrackerSerializer})
    def get(self, request: Request, pk: str) -> Response:
        from apps.workflow import tracker

        # licence applications included: every application type has a tracker (X9.4)
        return Response(tracker.build(_appealable_app(request, pk), for_citizen=True))


def _reinspection_left(app: Any) -> int | None:
    """Re-inspections still allowed after a failed inspection (None while none has failed)."""
    from apps.compliance import services as compliance_services
    from apps.workflow.enums import ApplicationState

    if app.vehicle_id is None or app.state != ApplicationState.FITNESS_FAILED:
        return None
    return compliance_services.reinspection_left(app.vehicle_id, app.pk)


class BookingView(_CitizenView):
    """The inspection booking of the citizen's application (W6.1): ``GET`` the mode, the free slots
    of the routed police division and the current booking; ``POST`` takes a slot or proposes up to
    three dates; the booking waits for the police to confirm."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request, pk: str) -> Response:
        from apps.police import selectors as police_selectors
        from apps.police import services as police_services
        from apps.police.serializers import BookingSerializer, SlotSerializer

        app = _app(request, pk)
        # a read: the division is worked out from the garage's ward, never saved here (the
        # booking request and the booking stage route and save it)
        division = (
            app.police_division if app.police_division_id else police_services.division_for(app)
        )
        booking = police_selectors.current_booking(app)
        slots = []
        if division is not None:
            slots = [
                s
                for s in police_selectors.slots_with_room(division)
                if s.capacity - int(getattr(s, "used", 0)) > 0
            ]
        return Response(
            {
                "mode": police_selectors.booking_mode(),
                "division": (
                    {
                        "id": str(division.pk),
                        "name_bn": division.name_bn,
                        "name_en": division.name_en,
                    }
                    if division
                    else None
                ),
                "can_book": police_services._booking_open(app)
                and not (booking and booking.status in ("REQUESTED", "CONFIRMED")),
                "slots": SlotSerializer(slots, many=True).data,
                "booking": BookingSerializer(booking).data if booking else None,
                # W6 audit: after a failed inspection the owner sees how many more are allowed
                "reinspection_left": _reinspection_left(app),
            }
        )

    @extend_schema(request=dict, responses={201: dict})
    def post(self, request: Request, pk: str) -> Response:
        from apps.police import services as police_services
        from apps.police.serializers import BookingSerializer, CitizenBookSerializer

        app = _app(request, pk)
        body = CitizenBookSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        d = body.validated_data
        booking = police_services.request_booking(
            actor=_user(request),
            application=app,
            slot_id=d["slot"].pk if d.get("slot") else None,
            dates=d.get("dates"),
            note=d["note"],
        )
        return Response(BookingSerializer(booking).data, status=status.HTTP_201_CREATED)


class BookingCancelView(_CitizenView):
    @extend_schema(request=None, responses={200: dict})
    def post(self, request: Request, pk: str) -> Response:
        from apps.police import selectors as police_selectors
        from apps.police import services as police_services
        from apps.police.serializers import BookingSerializer

        app = _app(request, pk)
        booking = police_selectors.current_booking(app)
        if booking is None:
            raise NotFound()
        data = request.data if isinstance(request.data, dict) else {}
        done = police_services.cancel(
            actor=_user(request), booking=booking, reason=str(data.get("reason", ""))
        )
        return Response(BookingSerializer(done).data)


def _form4_visible(cert: Any) -> bool:
    """Form-4 is the citizen's to download only when the Police-DSCC setting says so (W6.2) and the
    certificate is valid and has its PDF."""
    from apps.compliance.enums import CertStatus

    return bool(
        cert is not None
        and cert.status == CertStatus.VALID
        and cert.file_id is not None
        and settings_store.get_value("CITIZEN_CAN_SEE_FORM4")
    )


class Form4View(_CitizenView):
    """``GET /citizen/applications/{id}/form4/``: a 5-minute link to the countersigned fitness
    certificate of the citizen's own application, when the setting lets citizens see it."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request, pk: str) -> Response:
        app = _app(request, pk)
        cert = compliance.application_certificate(app.vehicle_id, app.pk)
        if not _form4_visible(cert) or cert is None or cert.file is None:
            raise NotFound()
        url, expires = storage.presign_get(cert.file.object_key, cert.file.original_name)
        audit.record(
            actor=_user(request),
            action=AuditAction.VIEW_SENSITIVE,
            entity="compliance.fitness_certificate",
            entity_id=cert.pk,
            after={"document": "form4_pdf"},
            request=request,
        )
        return Response({"url": url, "expires_at": expires.isoformat(), "cert_no": cert.cert_no})


def _neutral_chip_problem(insp: Any) -> list[dict[str, Any]]:
    """X13.2: a chassis chip that failed is one neutral line to the owner, never the reason."""
    from apps.tags import chips

    if not chips.failed_in(insp):
        return []
    return [
        {
            "name_bn": "পরিদর্শনে সমস্যা, অফিসে যোগাযোগ করুন",
            "name_en": "A problem was found at the inspection; contact the office",
            "measured_value": None,
            "limit_value": None,
            "unit": "",
        }
    ]


class InspectionView(_CitizenView):
    """The owner's view of the fitness inspection of their application: the outcome, the defects to
    repair and the defect notice (object-level check through ``_app``; no staff permission)."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request, pk: str) -> Response:
        app = _app(request, pk)
        insp = compliance.latest_application_inspection(app.vehicle_id, app.pk)
        if insp is None or insp.completed_at is None:
            return Response({"inspection": None})
        cert = getattr(insp, "certificate", None)
        failed = insp.results.select_related("item").filter(passed=False)
        reinspection_left = (
            compliance_services.reinspection_left(app.vehicle_id, app.pk)
            if insp.result == "FAIL"
            else 0
        )
        return Response(
            {
                "reinspection_left": reinspection_left,
                "form4_available": _form4_visible(cert),
                "inspection": {
                    "inspection_no": insp.inspection_no,
                    "kind": insp.kind,
                    "result": insp.result,
                    "inspected_at": insp.inspected_at,
                    "has_defect_notice": insp.defect_file_id is not None,
                    "failed": [
                        {
                            "name_bn": r.item.name_bn,
                            "name_en": r.item.name_en,
                            "measured_value": r.measured_value,
                            "limit_value": r.limit_value,
                            "unit": r.item.measure_unit,
                        }
                        for r in failed
                    ]
                    + _neutral_chip_problem(insp),
                    "certificate": (
                        {
                            "cert_no": cert.cert_no,
                            "status": cert.status,
                            "valid_until": cert.valid_until,
                        }
                        if cert
                        else None
                    ),
                },
            }
        )


class DefectNoticeView(_CitizenView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request, pk: str) -> Response:
        app = _app(request, pk)
        insp = compliance.latest_application_inspection(app.vehicle_id, app.pk)
        if insp is None or insp.defect_file is None:
            raise NotFound()
        url, expires = storage.presign_get(
            insp.defect_file.object_key, insp.defect_file.original_name
        )
        return Response({"url": url, "expires_at": expires.isoformat()})


class AppealView(_CitizenView):
    """The applicant's own appeal against a rejection: the deadline and status, and filing.

    A **licence** application is appealed here too (X9.1 H.4 (5), ADR-X74): it is rejected the
    same way, with the same deadline and the same appeal — only the applicant's own list keeps
    the licence applications apart.
    """

    def _state(self, app: Application) -> dict[str, Any]:
        from apps.workflow import letters
        from apps.workflow.models import Appeal

        appeal = Appeal.objects.filter(application=app).first()
        rejected = app.state in ("REJECTED", "APPEALED")
        deadline = letters.appeal_deadline(app) if rejected else None
        today = timezone.localdate()
        return {
            "can_appeal": bool(
                app.state == "REJECTED" and appeal is None and deadline and today <= deadline
            ),
            "deadline": deadline,
            "has_rejection_letter": app.rejection_letter_file_id is not None,
            # the same words as the letter: the applicant answers them in the appeal
            "reason_bn": app.decision_reason_bn if rejected else "",
            "reason_en": app.decision_reason_en if rejected else "",
            "appeal": (
                {
                    "appeal_no": appeal.appeal_no,
                    "filed_on": appeal.filed_on,
                    "decision": appeal.decision,
                    "decision_note": appeal.decision_note,
                    "has_letter": appeal.letter_file_id is not None,
                }
                if appeal
                else None
            ),
        }

    @extend_schema(responses={200: dict})
    def get(self, request: Request, pk: str) -> Response:
        return Response(self._state(_appealable_app(request, pk)))

    @extend_schema(request=dict, responses={201: dict})
    def post(self, request: Request, pk: str) -> Response:
        from apps.workflow import appeal_serializers, appeals

        app = _appealable_app(request, pk)
        body = appeal_serializers.FileAppealSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        appeals.file_appeal(
            actor=_user(request),
            application=app,
            grounds=body.validated_data["grounds"],
            file_ids=body.validated_data["file_ids"],
            request=request,
        )
        return Response(self._state(_appealable_app(request, pk)), status=status.HTTP_201_CREATED)


class CitizenLetterView(_CitizenView):
    """5-minute links to the applicant's own rejection letter or appeal decision letter.

    The rejection letter of a **licence** application is here too (X9.1 H.4 (5), ADR-X74): the
    appeal page shows it, so the letter must be reachable for the same applications.
    """

    @extend_schema(responses={200: dict})
    def get(self, request: Request, pk: str, kind: str) -> Response:
        from apps.workflow.models import Appeal

        app = _appealable_app(request, pk)
        if kind == "rejection":
            file = app.rejection_letter_file
        elif kind == "appeal":
            appeal = Appeal.objects.filter(application=app).first()
            file = appeal.letter_file if appeal else None
        else:
            raise NotFound()
        if file is None:
            raise NotFound()
        url, expires = storage.presign_get(file.object_key, file.original_name)
        return Response({"url": url, "expires_at": expires.isoformat()})


class InvoicesView(_CitizenView):
    """``GET /citizen/invoices/``: the citizen's own invoices, newest first."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        from apps.finance import selectors as finance_selectors
        from apps.finance.serializers import InvoiceSerializer

        rows = finance_selectors.own_invoices(_user(request)).order_by("-issue_date")[:100]
        return Response({"results": InvoiceSerializer(rows, many=True).data})


class DuesView(_CitizenView):
    """``GET /citizen/dues/``: what the citizen owes (open invoices) with the totals."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        from apps.finance import selectors as finance_selectors
        from apps.finance.enums import OPEN_INVOICE_STATUSES
        from apps.finance.serializers import InvoiceSerializer

        own = finance_selectors.own_invoices(_user(request))
        open_rows = own.filter(status__in=OPEN_INVOICE_STATUSES).order_by("due_date")
        slips = {str(pk) for pk in finance_selectors.slip_pending_ids(own)}
        waiting = {str(pk) for pk in finance_selectors.online_pending_ids(own)}
        items = [
            {
                **row,
                "slip_pending": str(row["id"]) in slips,
                "payment_pending": str(row["id"]) in waiting,
            }
            for row in InvoiceSerializer(open_rows, many=True).data
        ]
        return Response(
            {
                "summary": finance_selectors.due_summary(own),
                "items": items,
            }
        )


def _own_invoice(request: Request, pk: Any) -> Any:
    from apps.finance import selectors as finance_selectors

    invoice = finance_selectors.own_invoices(_user(request)).filter(pk=pk).first()
    if invoice is None:
        raise NotFound()
    return invoice


class InvoicePdfView(_CitizenView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request, pk: Any) -> Response:
        from apps.finance.views import invoice_pdf_link

        return Response(
            invoice_pdf_link(_own_invoice(request, pk), actor=_user(request), request=request)
        )


class InvoiceMushakView(_CitizenView):
    """``GET /citizen/invoices/{id}/mushak/``: the Mushak-6.3 of one of the citizen's own paid
    invoices (404 when the invoice is not theirs or has no valid Mushak-6.3)."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request, pk: Any) -> Response:
        from apps.finance import mushak

        invoice = _own_invoice(request, pk)
        row = getattr(invoice, "mushak", None)
        if row is None or row.status != "ISSUED":
            raise NotFound()
        return Response(mushak.pdf_link(row, actor=_user(request), request=request, remake=False))


class InvoiceMockPayView(_CitizenView):
    """``POST /citizen/invoices/{id}/mock-pay/``: only while ``PAYMENT_MODE=mock`` (404 else). The
    paid hooks follow (the form fee issues the application number)."""

    @extend_schema(request=None, responses={200: dict})
    def post(self, request: Request, pk: Any) -> Response:
        from apps.finance import invoices as finance_invoices
        from apps.finance.serializers import InvoiceSerializer

        if settings.PAYMENT_MODE != "mock":
            raise NotFound()
        invoice = _own_invoice(request, pk)
        finance_invoices.mock_pay(actor=_user(request), invoice_id=invoice.pk, request=request)
        invoice.refresh_from_db()
        return Response(InvoiceSerializer(invoice).data)


class NotificationsView(_CitizenView):
    """The citizen's own in-app notifications (never anyone else's)."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        from apps.notify.views import inbox_page

        return Response(inbox_page(_user(request), request.query_params))


class NotificationReadView(_CitizenView):
    @extend_schema(request=None, responses={200: dict})
    def post(self, request: Request, pk: str = "") -> Response:
        from apps.notify import services as notify_services

        user = _user(request)
        if pk == "all":
            notify_services.mark_all_read(user)
        else:
            try:
                found = notify_services.inbox(user).filter(pk=pk).exists()
            except Exception:  # a malformed id
                found = False
            if not found:
                raise NotFound()
            notify_services.mark_read(user, pk)
        return Response({"unread": notify_services.unread_count(user)})


class VehicleListView(_CitizenView):
    @extend_schema(responses=serializers.CitizenVehicleSerializer(many=True))
    def get(self, request: Request) -> Response:
        rows = selectors.my_vehicles(_user(request))
        return Response(serializers.CitizenVehicleSerializer(rows, many=True).data)


class VehicleRequestView(_CitizenView):
    """The owner starts a duplicate, a cancellation or a transfer of their own registration. The
    vehicle must be currently theirs (404 otherwise); the request follows the approval chain."""

    def get_throttles(self) -> list[Any]:
        return [VehicleRequestThrottle()]

    @extend_schema(request=dict, responses={201: dict})
    def post(self, request: Request, pk: str) -> Response:
        from apps.fleet.enums import LIVE_REGISTRATION_STATUSES
        from apps.workflow import registration_serializers

        vehicle = selectors.my_vehicles(_user(request)).filter(pk=pk).first()
        reg = (
            vehicle.registrations.filter(status__in=LIVE_REGISTRATION_STATUSES).first()
            if vehicle
            else None
        )
        if reg is None:
            raise NotFound()
        body = registration_serializers.RequestSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = dict(body.validated_data)
        kind = data.pop("type")
        data.pop("new_owner_id", None)  # a citizen names the buyer by NID only, never by person id
        data.pop("fee_receipt_no", None)  # only a counter operator records a receipt (audit X1)
        app = services.registration_request(
            user=_user(request),
            type=kind,
            registration=reg,
            data={k: str(v) for k, v in data.items()},
            request=request,
        )
        return Response(
            # the flags are for officers: they say things about the buyer
            {"id": str(app.pk), "application_no": app.application_no, "flags": []},
            status=status.HTTP_201_CREATED,
        )


def _my_live_registration(request: Request, pk: str) -> Any:
    """The live registration of a vehicle that is currently the caller's own (404 otherwise)."""
    from apps.fleet.enums import LIVE_REGISTRATION_STATUSES

    vehicle = selectors.my_vehicles(_user(request)).filter(pk=pk).first()
    reg = (
        vehicle.registrations.filter(status__in=LIVE_REGISTRATION_STATUSES).first()
        if vehicle
        else None
    )
    if reg is None:
        raise NotFound()
    return reg


class VehicleDriversView(_CitizenView):
    """The current drivers of one's own vehicle (to ask for one to be removed)."""

    @extend_schema(responses={200: serializers.CitizenVehicleDriverSerializer(many=True)})
    def get(self, request: Request, pk: str) -> Response:
        reg = _my_live_registration(request, pk)
        rows = services.vehicle_drivers(reg)
        return Response(serializers.CitizenVehicleDriverSerializer(rows, many=True).data)


class VehicleRideDriversView(_CitizenView):
    """RD1.2: who may drive one's own e-rickshaw in the ride app, by the owner's consent."""

    @extend_schema(responses={200: RideOwnerLinkSerializer(many=True)})
    def get(self, request: Request, pk: str) -> Response:
        vehicle = _my_live_registration(request, pk).vehicle
        return Response(
            RideOwnerLinkSerializer(onboarding.links_of_vehicle(vehicle), many=True).data
        )


class VehicleRideDriverView(_CitizenView):
    @extend_schema(responses={204: None})
    def delete(self, request: Request, pk: str, link_id: str) -> Response:
        """The owner takes the consent back; it counts at once."""
        vehicle = _my_live_registration(request, pk).vehicle
        link = onboarding.links_of_vehicle(vehicle).filter(pk=link_id).first()
        if link is None:
            raise NotFound()
        onboarding.revoke_link(
            link=link, actor=_user(request), reason="removed by the owner", request=request
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class VehicleServiceRequestView(_CitizenView):
    """The owner asks for their own details, battery or drivers to be changed (W8.1): the same
    request and chain as at the counter."""

    def get_throttles(self) -> list[Any]:
        return [VehicleRequestThrottle()]

    @extend_schema(request=serializers.CitizenServiceRequestSerializer, responses={201: dict})
    def post(self, request: Request, pk: str) -> Response:
        reg = _my_live_registration(request, pk)
        body = serializers.CitizenServiceRequestSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        app = services.service_request(
            user=_user(request),
            registration=reg,
            type=body.validated_data["type"],
            payload=dict(body.validated_data.get("payload") or {}),
            files=dict(body.validated_data["files"]),
            request=request,
        )
        return Response(
            {"id": str(app.pk), "application_no": app.application_no, "flags": app.flags},
            status=status.HTTP_201_CREATED,
        )


class VehicleFitnessRenewalView(_CitizenView):
    """The owner's fitness renewal (W6.3): GET says whether one can be started and why not, POST
    starts it. Own vehicles only (anything else is a 404)."""

    def _registration(self, request: Request, pk: str) -> Any:
        from apps.fleet.enums import LIVE_REGISTRATION_STATUSES

        try:
            uuid.UUID(pk)
        except ValueError:  # X18 B-007: not an id at all: the same 404 as a vehicle not theirs
            raise NotFound() from None
        vehicle = selectors.my_vehicles(_user(request)).filter(pk=pk).first()
        reg = (
            vehicle.registrations.filter(status__in=LIVE_REGISTRATION_STATUSES).first()
            if vehicle
            else None
        )
        if reg is None:
            raise NotFound()
        return reg

    @extend_schema(responses={200: dict})
    def get(self, request: Request, pk: str) -> Response:
        from apps.workflow import renewals

        return Response(renewals.status(self._registration(request, pk)))

    @extend_schema(request=None, responses={201: dict})
    def post(self, request: Request, pk: str) -> Response:
        from apps.workflow import renewals

        app = renewals.create_fitness_renewal(
            actor=_user(request),
            registration=self._registration(request, pk),
            channel="ONLINE",
            request=request,
        )
        return Response(
            {"id": str(app.pk), "application_no": app.application_no},
            status=status.HTTP_201_CREATED,
        )


class VehicleDocumentView(_CitizenView):
    """The owner's own Blue Book, plate or card (``kind`` is ``blue-book``, ``plate`` or ``card``):
    a 5-minute link, only for a vehicle the citizen currently owns (anything else is a 404),
    audited as EXPORT."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request, pk: str, kind: str) -> Response:
        file = _vehicle_paper(request, pk, kind)
        url, expires = storage.presign_get(file.object_key, file.original_name)
        return Response({"url": url, "expires_at": expires.isoformat(), "kind": kind})


def _vehicle_paper(request: Request, pk: str, kind: str) -> Any:
    from apps.core import audit
    from apps.core.enums import AuditAction

    if kind not in ("blue-book", "plate", "card"):
        raise NotFound()
    # W7.2: the card and the Blue Book are handed over at the DSCC desk; a citizen downloads
    # them only when the DSCC settings say so (off by default)
    if not mine.may_download(kind):
        raise BusinessRuleError.from_code("CITIZEN_DOWNLOAD_OFF")
    reg = _my_live_registration(request, pk)
    file = mine.vehicle_paper(reg, kind)
    if file is None:
        raise NotFound()
    audit.record(
        actor=_user(request),
        action=AuditAction.EXPORT,
        entity="fleet.registration",
        entity_id=reg.pk,
        after={"document": kind, "registration_no": reg.registration_no},
        request=request,
    )
    return file


class MineView(_CitizenView):
    """``GET /citizen/mine/`` (M4.3): the app's "vehicles and licences" tab."""

    @extend_schema(responses={200: serializers.MineSerializer})
    def get(self, request: Request) -> Response:
        return Response(serializers.MineSerializer(mine.build(_user(request))).data)


class MineVehiclePaperView(_CitizenView):
    """``GET /citizen/mine/vehicles/{id}/{kind}/``: the paper itself, by the same rules as the
    web's link. A phone sends its sign-in with it and need not reach the file store."""

    @extend_schema(responses={200: OpenApiTypes.BINARY})
    def get(self, request: Request, pk: str, kind: str) -> HttpResponse:
        return my_files.content(_vehicle_paper(request, pk, kind))


class MineLicencePdfView(_CitizenView):
    """``GET /citizen/mine/licences/{id}/pdf/``: the citizen's own licence PDF itself."""

    @extend_schema(responses={200: OpenApiTypes.BINARY})
    def get(self, request: Request, pk: str) -> HttpResponse:
        return my_files.content(licensing_views.pdf_file(request, licensing_views.own(request, pk)))


class ApprovedGaragesView(_CitizenView):
    """Approved garages with a free place to pick from (a citizen cannot add one, X2.2)."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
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
                    "capacity": g.capacity,
                    "free_places": geo_selectors.free_places(g),
                    # X7.3: the licence's number and last day
                    "licence_no": g.licence_no,
                    "licence_valid_to": g.licence_valid_to,
                }
                for g in selectors.approved_garages()
            ]
        )


class ZonesView(workflow_views.WizardZonesView):
    permission_classes = [IsCitizenUser]
    throttle_classes = [CitizenStepThrottle]


class ModelsView(workflow_views.WizardModelsView):
    permission_classes = [IsCitizenUser]
    throttle_classes = [CitizenStepThrottle]


class ChassisLookupView(_CitizenView):
    """``POST /citizen/chassis/``: the silent check (X2.2). The citizen sends a chassis number and
    the sale code printed on the sale invoice, or just the number when their own NID is the
    recorded buyer. The answer is the same whether the chassis is unknown, not sold, already
    registered, not approved or the code is wrong; only a match shows the manufacturer and model.
    The body, not the URL, carries the code. Limited per user and per address."""

    throttle_classes = [ChassisLookupUserThrottle, ChassisLookupIPThrottle]

    @extend_schema(request=serializers.ChassisClaimSerializer, responses={200: dict})
    def post(self, request: Request) -> Response:
        from apps.fleet import chassis_policy, chassis_services
        from apps.workflow import steps

        body = serializers.ChassisClaimSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        user = _user(request)
        person = Person.objects.filter(pk=user.person_id).first() if user.person_id else None
        with chassis_policy.pinned() as policy:
            chassis = self._claim(request, user, person, body.validated_data, policy)
        if chassis is None:
            refusal = steps.neutral_issue()
            return Response(
                {
                    "found": False,
                    "message_bn": refusal["message_bn"],
                    "message_en": refusal["message_en"],
                }
            )
        return Response(
            {
                "found": True,
                "chassis_master_id": str(chassis.pk),
                "claim_token": chassis_services.claim_token(user_id=user.pk, chassis=chassis),
                "manufacturer_name_bn": chassis.manufacturer.name_bn,
                "manufacturer_name_en": chassis.manufacturer.name_en,
                "model": chassis.model,
            }
        )

    def _claim(self, request: Request, user: Any, person: Any, data: Any, policy: Any) -> Any:
        from apps.fleet import chassis_services

        chassis = chassis_services.claim(
            chassis_no=data["chassis_no"],
            sale_code=data.get("sale_code", ""),
            # X10.3 audit: only a link an officer has verified stands for "I am the buyer"; anyone
            # can link an account by typing a NID and a date of birth. Without it the sale code
            # printed on the invoice is needed — but the recorded buyer's own tries are never
            # counted as wrong guesses (block A3, ADR-X44 point 6).
            citizen_nid_hash=person.nid_hash if person is not None else None,
            buyer_link_verified=bool(user.person_link_verified),
            user=user,
        )
        if not policy.sale_code:
            # X16: the number is the only key now, so every lookup is written down (no NID, no code)
            audit.record(
                actor=user,
                action=AuditAction.VIEW_SENSITIVE,
                entity="fleet.chassis_lookup",
                entity_id=chassis.pk if chassis is not None else user.pk,
                after={"found": chassis is not None},
                request=request,
            )
        return chassis


class ChassisPolicyView(_CitizenView):
    """``GET /citizen/chassis-policy/`` (X16): only what the chassis step needs to draw itself: does
    it ask for the sale code, and may a number that is not in the system be typed."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        from apps.fleet import chassis_policy
        from apps.fleet import selectors as fleet_selectors

        policy = chassis_policy.read()
        return Response(
            {
                "sale_code_required": policy.sale_code,
                "manual_allowed": policy.allow_unknown,
                "makers": fleet_selectors.maker_names() if policy.allow_unknown else [],
            }
        )


class WardsView(workflow_views.WizardWardsView):
    permission_classes = [IsCitizenUser]
    throttle_classes = [CitizenStepThrottle]


class FileUploadView(_CitizenView):
    """``POST /citizen/files/``: multipart ``file`` + ``purpose``; 30 an hour per citizen."""

    parser_classes = [MultiPartParser]
    throttle_classes = [UploadThrottle]

    @extend_schema(request=serializers.CitizenUploadSerializer, responses={201: FileSerializer})
    def post(self, request: Request) -> Response:
        ser = serializers.CitizenUploadSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        record = files.upload(
            actor=request.user,
            uploaded_file=ser.validated_data["file"],
            purpose=ser.validated_data["purpose"],
            app="citizen",
            request=request,
        )
        return Response(FileSerializer(record).data, status=status.HTTP_201_CREATED)
