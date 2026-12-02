"""Scored checklist API (X3.3): templates and runs under ``/api/v1/licensing/``, staff only."""

from typing import Any

from django.utils import timezone
from drf_spectacular.utils import extend_schema, extend_schema_field
from rest_framework import mixins, status, viewsets
from rest_framework import serializers as s
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core import audit, storage
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import HasPermission
from apps.iam.selectors import effective_access

from . import checklists, pdf_service, selectors
from .appointment_serializers import person_name
from .appointment_views import _uuid, reachable_application
from .enums import ChecklistItemType, ChecklistKind, ChecklistRunStatus
from .models import Appointment, ChecklistRun, ChecklistTemplate
from .serializers import FileLinkSerializer

PAGE = "page.checklists"
FILL = "checklist.fill"
EDIT = "checklist.manage_templates"


# ------------------------------------------------------------------ shapes


class ChecklistItemShapeSerializer(s.Serializer):
    code = s.CharField()
    name_bn = s.CharField()
    name_en = s.CharField()
    item_type = s.ChoiceField(choices=ChecklistItemType.choices)
    weight = s.DecimalField(max_digits=6, decimal_places=2)
    max_score = s.DecimalField(max_digits=6, decimal_places=2, allow_null=True, required=False)
    min_value = s.DecimalField(max_digits=10, decimal_places=2, allow_null=True, required=False)
    max_value = s.DecimalField(max_digits=10, decimal_places=2, allow_null=True, required=False)
    min_setting = s.CharField(required=False, allow_blank=True)
    max_setting = s.CharField(required=False, allow_blank=True)
    target_value = s.DecimalField(max_digits=10, decimal_places=2, allow_null=True, required=False)
    tolerance_setting = s.CharField(required=False, allow_blank=True)
    unit = s.CharField(required=False, allow_blank=True)
    is_mandatory = s.BooleanField()
    photo_required = s.BooleanField()


class ChecklistSectionShapeSerializer(s.Serializer):
    code = s.CharField()
    name_bn = s.CharField()
    name_en = s.CharField()
    pass_percent = s.DecimalField(max_digits=5, decimal_places=2, allow_null=True, required=False)
    pass_setting = s.CharField(required=False, allow_blank=True)
    items = ChecklistItemShapeSerializer(many=True)


class ChecklistTemplateSerializer(s.ModelSerializer):
    sections = s.SerializerMethodField()

    class Meta:
        model = ChecklistTemplate
        fields = [
            "id",
            "kind",
            "version",
            "name_bn",
            "name_en",
            "is_current",
            "pass_percent",
            "pass_setting",
            "sections",
        ]
        read_only_fields = fields

    @extend_schema_field(ChecklistSectionShapeSerializer(many=True))
    def get_sections(self, obj: ChecklistTemplate) -> list[dict[str, Any]]:
        out = []
        for section in obj.sections.prefetch_related("items"):
            out.append(
                {
                    "code": section.code,
                    "name_bn": section.name_bn,
                    "name_en": section.name_en,
                    "pass_percent": section.pass_percent,
                    "pass_setting": section.pass_setting,
                    "items": ChecklistItemShapeSerializer(section.items.all(), many=True).data,
                }
            )
        return out


class ChecklistPublishInput(s.Serializer):
    kind = s.ChoiceField(choices=ChecklistKind.choices)
    name_bn = s.CharField(max_length=150)
    name_en = s.CharField(max_length=150)
    pass_percent = s.DecimalField(max_digits=5, decimal_places=2, allow_null=True, required=False)
    pass_setting = s.CharField(required=False, allow_blank=True, default="")
    sections = s.ListField(child=s.DictField(), allow_empty=False, max_length=30)


class ChecklistRunSerializer(s.ModelSerializer):
    kind = s.CharField(source="template.kind", read_only=True)
    version = s.IntegerField(source="template.version", read_only=True)
    application_no = s.CharField(source="application.application_no", read_only=True)
    filled_by_name = s.SerializerMethodField()

    class Meta:
        model = ChecklistRun
        fields = [
            "id",
            "kind",
            "version",
            "application",
            "application_no",
            "appointment",
            "status",
            "filled_by_name",
            "total_points",
            "max_points",
            "percent",
            "result",
            "signed_at",
        ]
        read_only_fields = fields

    def get_filled_by_name(self, obj: ChecklistRun) -> str:
        return person_name(obj.filled_by)


class ChecklistRunDetailSerializer(ChecklistRunSerializer):
    template = ChecklistTemplateSerializer(read_only=True)
    answers = s.SerializerMethodField()
    limits = s.SerializerMethodField()
    missing = s.SerializerMethodField()
    summary = s.JSONField(read_only=True)

    class Meta(ChecklistRunSerializer.Meta):
        fields = [
            *ChecklistRunSerializer.Meta.fields,
            "template",
            "answers",
            "limits",
            "missing",
            "summary",
        ]
        read_only_fields = fields

    @extend_schema_field(s.DictField())
    def get_answers(self, obj: ChecklistRun) -> dict[str, Any]:
        keys = {i.pk: k for k, i in checklists.items_of(obj.template).items()}
        return {
            keys[a.item_id]: {
                "yes": a.value_yes,
                "number": str(a.value_number) if a.value_number is not None else None,
                "text": a.value_text,
                "remarks": a.remarks,
                "photo": str(a.photo_id) if a.photo_id else None,
                "passed": a.passed,
                "points": str(a.points) if a.points is not None else None,
            }
            for a in obj.answers.all()
        }

    @extend_schema_field(s.DictField())
    def get_limits(self, obj: ChecklistRun) -> dict[str, Any]:
        """Measured items' limits: what was applied (signed), else what applies today."""
        items = checklists.items_of(obj.template)
        stored = {a.item_id: (a.limit_min, a.limit_max) for a in obj.answers.all()}
        out: dict[str, Any] = {}
        for key, item in items.items():
            if item.item_type != ChecklistItemType.NUMBER:
                continue
            if obj.status == ChecklistRunStatus.SIGNED:
                low, high = stored.get(item.pk, (None, None))
            else:
                low, high = checklists.limits_of(item, timezone.localdate())
            out[key] = {
                "min": str(low) if low is not None else None,
                "max": str(high) if high is not None else None,
            }
        return out

    @extend_schema_field(s.ListField(child=s.CharField()))
    def get_missing(self, obj: ChecklistRun) -> list[str]:
        return [] if obj.status == ChecklistRunStatus.SIGNED else checklists.missing_items(obj)


class ChecklistStartInput(s.Serializer):
    application = s.UUIDField()
    kind = s.ChoiceField(choices=ChecklistKind.choices)
    appointment = s.UUIDField(required=False, allow_null=True)


class ChecklistAnswerInput(s.Serializer):
    item = s.CharField(max_length=90)
    yes = s.BooleanField(required=False, allow_null=True, default=None)
    number = s.CharField(required=False, allow_blank=True, allow_null=True, default=None)
    text = s.CharField(required=False, allow_blank=True, max_length=1000, default="")
    remarks = s.CharField(required=False, allow_blank=True, max_length=300, default="")
    photo = s.UUIDField(required=False, allow_null=True, default=None)


class ChecklistAnswersInput(s.Serializer):
    answers = ChecklistAnswerInput(many=True)


# ------------------------------------------------------------------ views


class TemplateViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """``GET ?kind=&current=1``; ``POST`` publishes the next version of a kind."""

    permission_classes = [HasPermission]
    permission_map = {
        "list": (PAGE, FILL, EDIT),
        "retrieve": (PAGE, FILL, EDIT),
        "create": EDIT,
    }
    serializer_class = ChecklistTemplateSerializer

    def get_queryset(self) -> Any:
        qs = ChecklistTemplate.objects.all().order_by("kind", "-version")
        params = self.request.query_params
        if params.get("kind"):
            qs = qs.filter(kind=params["kind"])
        if params.get("current") == "1":
            qs = qs.filter(is_current=True)
        return qs

    @extend_schema(request=ChecklistPublishInput, responses={201: ChecklistTemplateSerializer})
    def create(self, request: Request) -> Response:
        if not effective_access(request.user).is_all(EDIT):  # a city-wide master
            from rest_framework.exceptions import PermissionDenied

            raise PermissionDenied()
        body = ChecklistPublishInput(data=request.data)
        body.is_valid(raise_exception=True)
        template = checklists.publish_template(
            actor=request.user, request=request, **body.validated_data
        )
        return Response(ChecklistTemplateSerializer(template).data, status=status.HTTP_201_CREATED)


class RunViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """``GET ?application=``: the runs the user may reach (by application scope or assignment)."""

    permission_classes = [HasPermission]
    permission_map = {
        "list": (PAGE, FILL),
        "retrieve": (PAGE, FILL),
        "create": FILL,
        "answers": FILL,
        "sign": FILL,
        "pdf": (PAGE, FILL),
    }
    serializer_class = ChecklistRunSerializer

    def _code(self) -> str:
        if self.action in ("answers", "sign"):
            return FILL
        return PAGE if effective_access(self.request.user).has(PAGE) else FILL

    def get_queryset(self) -> Any:
        if getattr(self, "swagger_fake_view", False):  # the schema generator has no user
            return ChecklistRun.objects.none()
        qs = selectors.staff_runs(self.request.user, self._code()).order_by("-created_at")
        application = self.request.query_params.get("application")
        if self.action == "list" and application:
            qs = qs.filter(application_id=_uuid(application, "application"))
        return qs

    def get_serializer_class(self) -> Any:
        return ChecklistRunSerializer if self.action == "list" else ChecklistRunDetailSerializer

    def _out(self, run: ChecklistRun, code: int = 200) -> Response:
        fresh = (
            selectors.staff_runs(self.request.user, FILL).prefetch_related("answers").get(pk=run.pk)
        )
        return Response(ChecklistRunDetailSerializer(fresh).data, status=code)

    @extend_schema(request=ChecklistStartInput, responses={201: ChecklistRunDetailSerializer})
    def create(self, request: Request) -> Response:
        body = ChecklistStartInput(data=request.data)
        body.is_valid(raise_exception=True)
        d = body.validated_data
        app = reachable_application(request.user, (FILL,), d["application"])
        appointment = None
        if d.get("appointment"):
            appointment = Appointment.objects.filter(pk=d["appointment"], application=app).first()
            if appointment is None:
                raise NotFound()
        run = checklists.start_run(
            actor=request.user,
            application=app,
            kind=d["kind"],
            appointment=appointment,
            request=request,
        )
        return self._out(run, status.HTTP_201_CREATED)

    @extend_schema(request=ChecklistAnswersInput, responses={200: ChecklistRunDetailSerializer})
    @action(detail=True, methods=["put"])
    def answers(self, request: Request, pk: Any = None) -> Response:
        run = self.get_object()
        body = ChecklistAnswersInput(data=request.data)
        body.is_valid(raise_exception=True)
        checklists.save_answers(
            actor=request.user,
            run=run,
            answers=body.validated_data["answers"],
            request=request,
        )
        return self._out(run)

    @extend_schema(request=None, responses={200: ChecklistRunDetailSerializer})
    @action(detail=True, methods=["post"])
    def sign(self, request: Request, pk: Any = None) -> Response:
        run = self.get_object()
        checklists.sign(actor=request.user, run=run, request=request)
        return self._out(run)

    @extend_schema(responses={200: FileLinkSerializer})
    @action(detail=True, methods=["get"])
    def pdf(self, request: Request, pk: Any = None) -> Response:
        run = self.get_object()
        if run.status != ChecklistRunStatus.SIGNED:
            raise BusinessRuleError.from_code("CHECKLIST_NOT_SIGNED")
        file = run.pdf_file or pdf_service.make_checklist_pdf(run_id=run.pk, actor=request.user)
        if file is None:
            raise NotFound()
        url, expires = storage.presign_get(file.object_key, file.original_name)
        audit.record(
            actor=request.user,
            action=AuditAction.EXPORT,
            entity="licensing.checklist_run",
            entity_id=run.pk,
            after={"document": "checklist_pdf"},
            request=request,
        )
        return Response({"url": url, "expires_at": expires.isoformat()})
