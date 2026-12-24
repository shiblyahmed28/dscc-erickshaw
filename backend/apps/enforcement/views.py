"""Enforcement API views (W10.1). Designed for mobile: token auth, idempotency keys."""

from typing import Any
from uuid import UUID

from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import HasPermission, user_has_permission
from apps.person.models import Person

from . import filing, history, idempotency, offences, selectors, services
from .models import EnfEvidence, EnfOffenceFine, EnfOffenceType
from .serializers import (
    AccidentInput,
    AccidentSerializer,
    AccidentStatusInput,
    AccidentVehicleInfoInput,
    AccidentVehicleInfoSerializer,
    AttachEvidenceInput,
    CaseActionInput,
    CaseOptionsSerializer,
    CasePreviewInput,
    CasePreviewSerializer,
    EnfCaseSerializer,
    EnfEvidenceSerializer,
    EnfOffenceFineSerializer,
    EnfOffenceTypeSerializer,
    FileCaseInput,
    FileCasesInput,
    FiledCasesSerializer,
    FineChangeInput,
    FineChangeResult,
    FineDeleteInput,
    HistoryQuery,
    HistorySerializer,
    OffenceCreateInput,
    OffenceUpdateInput,
    SubjectSearchInput,
    SubjectSearchResult,
)

CASE = "enforcement.case"
ACCIDENT = "enforcement.accident"


class OffenceTypeViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Rule 19 offence types with the fine in effect today. Officers filing cases read the active
    ones; the police administrator (``settings.police.enforcement``) also sees inactive ones
    (``?all=1``), adds offences and changes fines from a date (X1.3)."""

    permission_classes = [HasPermission]
    permission_map = {
        "list": ("page.enforcement", offences.MANAGE),
        "retrieve": ("page.enforcement", offences.MANAGE),
        "create": offences.MANAGE,
        "partial_update": offences.MANAGE,
        "versions": offences.MANAGE,
        "change_fine": offences.MANAGE,
        "delete_fine": offences.MANAGE,
    }
    serializer_class = EnfOffenceTypeSerializer
    pagination_class = None

    def get_queryset(self):
        qs = EnfOffenceType.objects.all().order_by("offence_code")
        admin = user_has_permission(self.request.user, offences.MANAGE)
        if self.action in ("list", "retrieve") and not (
            admin and self.request.query_params.get("all") == "1"
        ):
            qs = qs.filter(is_active=True)
        return qs

    @extend_schema(request=OffenceCreateInput, responses={201: EnfOffenceTypeSerializer})
    def create(self, request: Request) -> Response:
        ser = OffenceCreateInput(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        offence = offences.create_offence(
            actor=request.user,
            offence_code=d["offence_code"],
            title_bn=d["title_bn"],
            title_en=d["title_en"],
            description_bn=d.get("description_bn", ""),
            description_en=d.get("description_en", ""),
            rule_ref=d.get("rule_ref") or offences.RULE_REF,
            fine_amount=d["fine_amount"],
            repeat_amount=d.get("repeat_amount"),
            vat_applicable=d.get("vat_applicable", False),
            effective_from=d.get("effective_from"),
            request=request,
        )
        return Response(EnfOffenceTypeSerializer(offence).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=OffenceUpdateInput, responses={200: EnfOffenceTypeSerializer})
    def partial_update(self, request: Request, pk: str) -> Response:
        ser = OffenceUpdateInput(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        offence = offences.update_offence(
            actor=request.user,
            offence=self.get_object(),
            values=dict(ser.validated_data),
            request=request,
        )
        return Response(EnfOffenceTypeSerializer(offence).data)

    @extend_schema(responses={200: EnfOffenceFineSerializer(many=True)})
    @action(detail=True, methods=["get"], url_path="versions")
    def versions(self, request: Request, pk: str) -> Response:
        offence = self.get_object()
        rows = EnfOffenceFine.objects.filter(offence_type=offence).order_by("-effective_from")
        return Response(EnfOffenceFineSerializer(rows, many=True).data)

    @extend_schema(request=FineChangeInput, responses={200: FineChangeResult})
    @action(detail=True, methods=["post"], url_path="change-fine")
    def change_fine(self, request: Request, pk: str) -> Response:
        """A new fine from a date; with ``dry_run`` only the plan is returned."""
        ser = FineChangeInput(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        outcome = offences.change_fine(
            actor=request.user,
            offence=self.get_object(),
            fine_amount=d["fine_amount"],
            repeat_amount=d.get("repeat_amount"),
            vat_applicable=d.get("vat_applicable"),
            effective_from=d["effective_from"],
            reason=d["reason"],
            dry_run=d.get("dry_run", False),
            request=request,
        )
        return Response(
            {
                "plan": outcome.plan.as_dict(),
                "version": EnfOffenceFineSerializer(outcome.version).data
                if outcome.version
                else None,
            }
        )

    @extend_schema(request=FineDeleteInput, responses={204: None})
    @action(detail=True, methods=["post"], url_path="delete-fine")
    def delete_fine(self, request: Request, pk: str) -> Response:
        """Take back a scheduled fine that has not started yet."""
        ser = FineDeleteInput(data=request.data)
        ser.is_valid(raise_exception=True)
        offence = self.get_object()
        version = EnfOffenceFine.objects.filter(
            pk=ser.validated_data["version_id"], offence_type=offence
        ).first()
        if version is None:
            raise NotFound()
        offences.delete_future_fine(
            actor=request.user,
            version=version,
            reason=ser.validated_data["reason"],
            request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


FILING_FIELDS = (
    "subject_type",
    "subject_id",
    "driver_profile_id",
    "police_division_id",
    "occurred_at",
    "place",
    "ward_id",
    "notes",
)


def _filing(d: dict[str, Any]) -> dict[str, Any]:
    """The service arguments of a validated filing body."""
    return {
        **{name: d.get(name) for name in FILING_FIELDS},
        "evidence_file_ids": d.get("evidence_file_ids") or [],
        "warn_duplicate": not d.get("confirm_duplicate"),
    }


class _Filed:
    """Several cases filed together, remembered under one idempotency key."""

    def __init__(self, cases: list[Any]) -> None:
        self.cases = cases
        self.pk = ",".join(str(c.pk) for c in cases)


class CaseViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Enforcement cases, scoped to the officer's police division."""

    permission_classes = [HasPermission]
    permission_map = {
        "list": selectors.READ_CASES,  # case.view reads, read-only (X1.3)
        "retrieve": selectors.READ_CASES,
        "create": "violation.record",
        "file_many": "violation.record",
        "filing_options": "violation.record",
        "search": "violation.record",
        "preview": "violation.record",
        "settle": "case.manage",
        "forward_to_court": "case.manage",
        "withdraw": "case.manage",
        "attach_evidence": "violation.record",
    }
    serializer_class = EnfCaseSerializer

    def get_queryset(self):
        code = self.permission_map.get(str(self.action), "case.manage")
        if code == selectors.READ_CASES:
            return selectors.readable_cases(self.request.user)
        return selectors.scoped_cases(self.request.user, str(code))

    def list(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        qs = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(qs)
        if page is not None:
            ser = self.get_serializer(page, many=True)
            return self.get_paginated_response(ser.data)
        ser = self.get_serializer(qs, many=True)
        return Response(ser.data)

    @extend_schema(request=FileCaseInput, responses={201: EnfCaseSerializer})
    def create(self, request: Request) -> Response:
        """File a new Rule 19 case (mobile-friendly: idempotency key in header)."""
        ser = FileCaseInput(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data

        user = request.user
        d["notes"] = d["notes"] or d["resolution_note"]
        case, replayed = idempotency.run_once(
            request,
            "case",
            d,
            lambda: services.file_case(
                actor=user, offence_code=d["offence_code"], request=request, **_filing(d)
            ),
            lambda pk: selectors.scoped_cases(user, "violation.record").filter(pk=pk).first(),
        )
        return Response(
            EnfCaseSerializer(case, context={"request": request}).data,
            status=status.HTTP_200_OK if replayed else status.HTTP_201_CREATED,
        )

    @extend_schema(request=FileCasesInput, responses={201: FiledCasesSerializer})
    @action(detail=False, methods=["post"], url_path="file")
    def file_many(self, request: Request) -> Response:
        """One case per chosen offence, all or none (X4.1); same idempotency key rule."""
        ser = FileCasesInput(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        user = request.user

        def load(ids: str) -> _Filed | None:
            wanted = ids.split(",")
            found = {
                str(c.pk): c
                for c in selectors.scoped_cases(user, "violation.record").filter(pk__in=wanted)
            }
            return _Filed([found[i] for i in wanted]) if len(found) == len(wanted) else None

        filed, replayed = idempotency.run_once(
            request,
            "cases",
            d,
            lambda: _Filed(
                services.file_cases(
                    actor=user, offence_codes=d["offence_codes"], request=request, **_filing(d)
                )
            ),
            load,
        )
        return Response(
            {"cases": EnfCaseSerializer(filed.cases, many=True, context={"request": request}).data},
            status=status.HTTP_200_OK if replayed else status.HTTP_201_CREATED,
        )

    @extend_schema(responses={200: CaseOptionsSerializer})
    @action(detail=False, methods=["get"], url_path="options")
    def filing_options(self, request: Request) -> Response:
        # not named ``options``: that is the view's handler of the HTTP OPTIONS method
        return Response(filing.options(request.user))

    @extend_schema(request=SubjectSearchInput, responses={200: SubjectSearchResult})
    @action(detail=False, methods=["post"])
    def search(self, request: Request) -> Response:
        """A POST because the term may be a NID, which never goes into a URL."""
        ser = SubjectSearchInput(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        return Response({"results": filing.search(request.user, d["q"], by_nid=d["by_nid"])})

    @extend_schema(request=CasePreviewInput, responses={200: CasePreviewSerializer})
    @action(detail=False, methods=["post"])
    def preview(self, request: Request) -> Response:
        """Who will pay and how much, before anything is saved."""
        ser = CasePreviewInput(data=request.data)
        ser.is_valid(raise_exception=True)
        return Response(filing.preview(request.user, **ser.validated_data))

    @extend_schema(request=CaseActionInput, responses={200: EnfCaseSerializer})
    @action(detail=True, methods=["post"], url_path="settle")
    def settle(self, request: Request, pk: str) -> Response:
        case = self.get_object()
        ser = CaseActionInput(data=request.data)
        ser.is_valid(raise_exception=True)
        case = services.settle_case(
            case=case,
            actor=request.user,
            resolution_note=ser.validated_data.get("resolution_note", ""),
            request=request,
        )
        return Response(EnfCaseSerializer(case, context={"request": request}).data)

    @extend_schema(request=CaseActionInput, responses={200: EnfCaseSerializer})
    @action(detail=True, methods=["post"], url_path="forward-to-court")
    def forward_to_court(self, request: Request, pk: str) -> Response:
        case = self.get_object()
        ser = CaseActionInput(data=request.data)
        ser.is_valid(raise_exception=True)
        case = services.forward_to_court(
            case=case,
            actor=request.user,
            resolution_note=ser.validated_data.get("resolution_note", ""),
            request=request,
        )
        return Response(EnfCaseSerializer(case, context={"request": request}).data)

    @extend_schema(request=CaseActionInput, responses={200: EnfCaseSerializer})
    @action(detail=True, methods=["post"], url_path="withdraw")
    def withdraw(self, request: Request, pk: str) -> Response:
        case = self.get_object()
        ser = CaseActionInput(data=request.data)
        ser.is_valid(raise_exception=True)
        case = services.withdraw_case(
            case=case,
            actor=request.user,
            resolution_note=ser.validated_data.get("resolution_note", ""),
            request=request,
        )
        return Response(EnfCaseSerializer(case, context={"request": request}).data)

    @extend_schema(request=AttachEvidenceInput, responses={200: EnfCaseSerializer})
    @action(detail=True, methods=["post"], url_path="attach-evidence")
    def attach_evidence(self, request: Request, pk: str) -> Response:
        case = self.get_object()
        ser = AttachEvidenceInput(data=request.data)
        ser.is_valid(raise_exception=True)
        services.attach_evidence(
            case=case, actor=request.user, file_ids=ser.validated_data["file_ids"], request=request
        )
        case.refresh_from_db()
        return Response(EnfCaseSerializer(case, context={"request": request}).data)


class EvidenceViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Evidence items (append-only: no create/update/delete here — use case.attach_evidence)."""

    permission_classes = [HasPermission]
    permission_map = {"list": selectors.READ_CASES, "retrieve": selectors.READ_CASES}
    serializer_class = EnfEvidenceSerializer

    def get_queryset(self):
        qs = EnfEvidence.objects.select_related("file", "captured_by").filter(
            case__in=selectors.readable_cases(self.request.user)
        )
        case_id = self.request.query_params.get("case")
        if case_id:
            try:
                qs = qs.filter(case_id=UUID(case_id))
            except ValueError:
                return qs.none()
        return qs.order_by("captured_at", "pk")

    def list(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        qs = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(qs)
        if page is not None:
            ser = self.get_serializer(page, many=True)
            return self.get_paginated_response(ser.data)
        ser = self.get_serializer(qs, many=True)
        return Response(ser.data)


class AccidentViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Traffic accidents recorded by police (Rule 18). Reading follows ``READ_ACCIDENTS`` with
    each permission's scope; recording and the status moves have their own."""

    permission_classes = [HasPermission]
    permission_map = {
        "list": selectors.READ_ACCIDENTS,
        "retrieve": selectors.READ_ACCIDENTS,
        "create": "accident.record",
        "filing_options": "accident.record",
        "search": "accident.record",
        "vehicle_info": "accident.record",
        "attach_files": "accident.record",
        "move": "accident.manage",
    }
    serializer_class = AccidentSerializer

    def get_queryset(self):
        code = self.permission_map.get(str(self.action), selectors.READ_ACCIDENTS)
        if code == selectors.READ_ACCIDENTS:
            qs = selectors.readable_accidents(self.request.user)
        else:
            qs = selectors.scoped_accidents(self.request.user, str(code))
        return qs.order_by("-reported_at", "pk")

    def list(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        qs = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(qs)
        if page is not None:
            ser = self.get_serializer(page, many=True)
            return self.get_paginated_response(ser.data)
        ser = self.get_serializer(qs, many=True)
        return Response(ser.data)

    def _shown(self, request: Request, accident: Any, code: int = 200) -> Response:
        fresh = selectors.accident_queryset().get(pk=accident.pk)
        return Response(AccidentSerializer(fresh, context={"request": request}).data, status=code)

    @extend_schema(request=AccidentInput, responses={201: AccidentSerializer})
    def create(self, request: Request) -> Response:
        """Record a new traffic accident (mobile-friendly: idempotency key in header)."""
        ser = AccidentInput(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data

        user = request.user
        accident, replayed = idempotency.run_once(
            request,
            "accident",
            d,
            lambda: services.record_accident(actor=user, request=request, **d),
            lambda pk: selectors.scoped_accidents(user).filter(pk=pk).first(),
        )
        return self._shown(
            request, accident, status.HTTP_200_OK if replayed else status.HTTP_201_CREATED
        )

    @extend_schema(responses={200: CaseOptionsSerializer})
    @action(detail=False, methods=["get"], url_path="options")
    def filing_options(self, request: Request) -> Response:
        return Response(filing.options(request.user, code="accident.record"))

    @extend_schema(request=SubjectSearchInput, responses={200: SubjectSearchResult})
    @action(detail=False, methods=["post"])
    def search(self, request: Request) -> Response:
        """A POST because the term may be a NID, which never goes into a URL."""
        ser = SubjectSearchInput(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        found = filing.search(request.user, d["q"], by_nid=d["by_nid"], code="accident.record")
        return Response({"results": found})

    @extend_schema(request=AccidentVehicleInfoInput, responses={200: AccidentVehicleInfoSerializer})
    @action(detail=False, methods=["post"], url_path="vehicle-info")
    def vehicle_info(self, request: Request) -> Response:
        ser = AccidentVehicleInfoInput(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        info = filing.vehicle_info(
            request.user, d["vehicle_id"], code="accident.record", on=d["on"]
        )
        return Response(info)

    @extend_schema(request=AccidentStatusInput, responses={200: AccidentSerializer})
    @action(detail=True, methods=["post"], url_path="status")
    def move(self, request: Request, pk: str) -> Response:
        accident = self.get_object()
        ser = AccidentStatusInput(data=request.data)
        ser.is_valid(raise_exception=True)
        services.move_accident(
            actor=request.user,
            accident=accident,
            to=ser.validated_data["status"],
            note=ser.validated_data.get("note", ""),
            request=request,
        )
        return self._shown(request, accident)

    @extend_schema(request=AttachEvidenceInput, responses={200: AccidentSerializer})
    @action(detail=True, methods=["post"], url_path="attach-files")
    def attach_files(self, request: Request, pk: str) -> Response:
        accident = self.get_object()
        ser = AttachEvidenceInput(data=request.data)
        ser.is_valid(raise_exception=True)
        services.attach_accident_files(
            actor=request.user,
            accident=accident,
            file_ids=ser.validated_data["file_ids"],
            request=request,
        )
        return self._shown(request, accident)


class HistoryView(APIView):
    """``GET /enforcement/history/?vehicle=|person=|licence=`` (X4.2): the cases, fines and
    accidents of one vehicle or person, as far as the reader may read them."""

    permission_classes = [HasPermission]
    permission_map = {"get": tuple(dict.fromkeys(selectors.READ_CASES + selectors.READ_ACCIDENTS))}

    @extend_schema(parameters=[HistoryQuery], responses={200: HistorySerializer})
    def get(self, request: Request) -> Response:
        ser = HistoryQuery(data=request.query_params)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        if "vehicle" in d:
            return Response(history.of_vehicle(request.user, d["vehicle"]))
        if "person" in d:
            person = Person.objects.filter(pk=d["person"]).first()
        else:
            person = history.holder_of(request.user, d["licence"])
        if person is None:
            raise NotFound()
        return Response(history.of_person(request.user, person))
