"""Approval API (docs/API.md `workflow`): the task inbox and its actions, and the policies.

Inbox and task detail need ``page.approvals``; deciding needs ``approval.act``; escalating
``approval.escalate``; reassigning ``approval.reassign``; policies ``page.settings`` (read) and
``settings.policies_manage`` (write). A task outside the officer's zone is a 404.
"""

from datetime import date
from typing import Any, cast

from django.db.models import Q, QuerySet
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import HasPermission
from apps.iam.models import User

from . import approval_policies, approval_selectors, approvals, fitness
from . import approval_serializers as ser
from .enums import OPEN_TASK_STATUSES
from .models import ApprovalPolicy, ApprovalTask


def _user(request: Request) -> User:
    return cast(User, request.user)


def _target(pk: Any) -> User:
    try:
        user = User.objects.filter(pk=pk).first()
    except ValueError, TypeError:
        user = None
    if user is None:
        raise BusinessRuleError.from_code("ESCALATE_TARGET_INVALID")
    return user


class ApprovalTaskViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    permission_classes = [HasPermission]
    permission_map = {
        "list": "page.approvals",
        "retrieve": "page.approvals",
        "counts": "page.approvals",
        "claim": "approval.act",
        "release": "approval.act",
        "approve": "approval.act",
        "countersign": "fitness.countersign",
        "reject": "approval.act",
        "return_for_correction": "approval.act",
        "clarify": "approval.act",
        "escalate": "approval.escalate",
        "escalation_targets": "approval.escalate",
        "reassign": "approval.reassign",
        "reassign_targets": "approval.reassign",
    }

    def get_serializer_class(self) -> Any:
        return (
            ser.ApprovalTaskSerializer
            if self.action == "list"
            else ser.ApprovalTaskDetailSerializer
        )

    def get_queryset(self) -> QuerySet[ApprovalTask]:
        p = self.request.query_params
        view = p.get("view", "mine")
        qs = approval_selectors.visible_tasks(
            _user(self.request), view if view in ("mine", "unclaimed", "all") else "mine"
        )
        if state := p.get("state"):
            # X12.5: "OPEN" is the Path inbox's "all": tasks still waiting (pending, escalated)
            qs = (
                qs.filter(status__in=OPEN_TASK_STATUSES)
                if state == "OPEN"
                else qs.filter(status=state)
            )
        if due := p.get("due_on", "").strip():
            try:
                qs = qs.filter(due_on=date.fromisoformat(due))
            except ValueError:
                raise ValidationError({"due_on": "a date, YYYY-MM-DD"}) from None
        if sla := p.get("sla"):
            qs = qs.filter(sla_state=sla)
        if zone := p.get("zone"):
            qs = qs.filter(application__op_zone__code=zone)
        if kind := p.get("type"):
            qs = qs.filter(application__type=kind)
        if step := p.get("step", "").strip():
            # X12.5: a station of the transit line opens the inbox at that step
            if not (step.isascii() and step.isdigit()):
                raise ValidationError({"step": "a step number"})
            qs = qs.filter(step__step_no=int(step))
        if q := p.get("q", "").strip():
            qs = qs.filter(
                Q(application__application_no__icontains=q)
                | Q(application__applicant_person__name_bn__icontains=q)
                | Q(application__applicant_person__name_en__icontains=q)
                | Q(application__vehicle__chassis_no__icontains=q.replace(" ", "").upper())
            )
        return qs.distinct()

    def get_object(self) -> ApprovalTask:
        task = approval_selectors.get_task(_user(self.request), self.kwargs["pk"])
        if task is None:
            raise NotFound()
        return task

    def _out(self, request: Request, task: ApprovalTask) -> Response:
        fresh = approval_selectors.task_queryset().get(pk=task.pk)
        return Response(ser.ApprovalTaskDetailSerializer(fresh, context={"request": request}).data)

    @extend_schema(
        parameters=[
            OpenApiParameter("view", str, description="mine | unclaimed | all"),
            OpenApiParameter(
                "state", str, description="a status, or OPEN for pending and escalated"
            ),
            OpenApiParameter("due_on", str, description="a date, YYYY-MM-DD"),
            OpenApiParameter("sla", str, description="GREEN | AMBER | RED"),
            OpenApiParameter("zone", str, description="zone code"),
            OpenApiParameter("type", str, description="application type"),
            OpenApiParameter("step", int, description="step number of the task's step"),
            OpenApiParameter("q", str),
        ]
    )
    def list(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().list(request, *args, **kwargs)

    @extend_schema(responses={200: dict})
    @action(detail=False, methods=["get"], pagination_class=None)
    def counts(self, request: Request) -> Response:
        """Numbers for the sidebar badge: my tasks, unclaimed ones, my overdue ones."""
        return Response(approval_selectors.counts(_user(request)))

    @extend_schema(request=None, responses={200: ser.ApprovalTaskDetailSerializer})
    @action(detail=True, methods=["post"])
    def claim(self, request: Request, pk: str) -> Response:
        task = approvals.claim(actor=_user(request), task=self.get_object(), request=request)
        return self._out(request, task)

    @extend_schema(request=None, responses={200: ser.ApprovalTaskDetailSerializer})
    @action(detail=True, methods=["post"])
    def release(self, request: Request, pk: str) -> Response:
        task = approvals.release(actor=_user(request), task=self.get_object(), request=request)
        return self._out(request, task)

    @extend_schema(request=ser.CommentSerializer, responses={200: ser.ApprovalTaskDetailSerializer})
    @action(detail=True, methods=["post"])
    def approve(self, request: Request, pk: str) -> Response:
        obj = self.get_object()
        body = ser.CommentSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        task = approvals.approve(
            actor=_user(request),
            task=obj,
            comment=body.validated_data["comment"],
            limit_acknowledged=body.validated_data["limit_acknowledged"],
            chassis_decision=(
                {k: str(v) if k == "manufacturer" else v for k, v in dec.items()}
                if (dec := body.validated_data.get("chassis_decision"))
                else None
            ),
            request=request,
        )
        return self._out(request, task)

    @extend_schema(request=ser.CommentSerializer, responses={200: ser.ApprovalTaskDetailSerializer})
    @action(detail=True, methods=["post"])
    def countersign(self, request: Request, pk: str) -> Response:
        """Traffic step: countersign the fitness certificate and approve the task together."""
        obj = self.get_object()
        body = ser.CommentSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        task = fitness.countersign_and_approve(
            actor=_user(request),
            task=obj,
            comment=body.validated_data["comment"],
            request=request,
        )
        return self._out(request, task)

    @extend_schema(request=ser.RejectSerializer, responses={200: ser.ApprovalTaskDetailSerializer})
    @action(detail=True, methods=["post"])
    def reject(self, request: Request, pk: str) -> Response:
        obj = self.get_object()
        body = ser.RejectSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        approvals.reject(
            actor=_user(request),
            task=obj,
            reason_bn=body.validated_data["reason_bn"],
            reason_en=body.validated_data["reason_en"],
            request=request,
        )
        return self._out(request, obj)

    @extend_schema(request=ser.ReasonSerializer, responses={200: ser.ApprovalTaskDetailSerializer})
    @action(detail=True, methods=["post"], url_path="return")
    def return_for_correction(self, request: Request, pk: str) -> Response:
        obj = self.get_object()
        body = ser.ReasonSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        approvals.return_for_correction(
            actor=_user(request), task=obj, reason=body.validated_data["reason"], request=request
        )
        return self._out(request, obj)

    @extend_schema(
        request=ser.QuestionSerializer, responses={200: ser.ApprovalTaskDetailSerializer}
    )
    @action(detail=True, methods=["post"])
    def clarify(self, request: Request, pk: str) -> Response:
        obj = self.get_object()
        body = ser.QuestionSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        approvals.request_clarification(
            actor=_user(request),
            task=obj,
            question=body.validated_data["question"],
            request=request,
        )
        return self._out(request, obj)

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], url_path="escalation-targets", pagination_class=None)
    def escalation_targets(self, request: Request, pk: str) -> Response:
        return Response(approvals.escalation_targets(_user(request), self.get_object()))

    @extend_schema(request=ser.TargetSerializer, responses={200: ser.ApprovalTaskDetailSerializer})
    @action(detail=True, methods=["post"])
    def escalate(self, request: Request, pk: str) -> Response:
        obj = self.get_object()
        body = ser.TargetSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        new = approvals.escalate(
            actor=_user(request),
            task=obj,
            to_user=_target(body.validated_data["to_user_id"]),
            reason=body.validated_data["reason"],
            request=request,
        )
        return self._out(request, new)

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], url_path="reassign-targets", pagination_class=None)
    def reassign_targets(self, request: Request, pk: str) -> Response:
        return Response(approvals.reassign_targets(self.get_object()))

    @extend_schema(request=ser.TargetSerializer, responses={200: ser.ApprovalTaskDetailSerializer})
    @action(detail=True, methods=["post"])
    def reassign(self, request: Request, pk: str) -> Response:
        obj = self.get_object()
        body = ser.TargetSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        task = approvals.reassign(
            actor=_user(request),
            task=obj,
            to_user=_target(body.validated_data["to_user_id"]),
            request=request,
        )
        return self._out(request, task)


class PolicyViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [HasPermission]
    permission_map = {
        "list": "page.settings",
        "retrieve": "page.settings",
        "roles": "page.settings",
        "validate": "page.settings",
        "create": "settings.policies_manage",
        "update": "settings.policies_manage",
        "activate": "settings.policies_manage",
        "deactivate": "settings.policies_manage",
    }
    serializer_class = ser.PolicySerializer
    pagination_class = None
    http_method_names = ["get", "post", "put", "head", "options"]

    def get_queryset(self) -> QuerySet[ApprovalPolicy]:
        qs = ApprovalPolicy.objects.select_related("op_zone").prefetch_related("steps__role")
        t = self.request.query_params.get("type")
        return qs.filter(application_type=t) if t else qs

    def _out(self, policy: ApprovalPolicy, code: int = status.HTTP_200_OK) -> Response:
        fresh = self.get_queryset().get(pk=policy.pk)
        return Response(ser.PolicySerializer(fresh).data, status=code)

    @extend_schema(request=ser.PolicyInput, responses={201: ser.PolicySerializer})
    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        body = ser.PolicyInput(data=request.data)
        body.is_valid(raise_exception=True)
        policy = approval_policies.create_policy(
            actor=_user(request), data=dict(body.validated_data), request=request
        )
        return self._out(policy, status.HTTP_201_CREATED)

    @extend_schema(request=ser.PolicyInput, responses={200: ser.PolicySerializer})
    def update(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        body = ser.PolicyInput(data=request.data)
        body.is_valid(raise_exception=True)
        policy = approval_policies.update_policy(
            actor=_user(request),
            policy=self.get_object(),
            data=dict(body.validated_data),
            request=request,
        )
        return self._out(policy)

    @extend_schema(request=None, responses={200: ser.PolicySerializer})
    @action(detail=True, methods=["post"])
    def activate(self, request: Request, pk: str) -> Response:
        policy = approval_policies.set_active(
            actor=_user(request), policy=self.get_object(), active=True, request=request
        )
        return self._out(policy)

    @extend_schema(request=None, responses={200: ser.PolicySerializer})
    @action(detail=True, methods=["post"])
    def deactivate(self, request: Request, pk: str) -> Response:
        policy = approval_policies.set_active(
            actor=_user(request), policy=self.get_object(), active=False, request=request
        )
        return self._out(policy)

    @extend_schema(request=ser.PolicyValidateInput, responses={200: dict})
    @action(detail=False, methods=["post"])
    def validate(self, request: Request) -> Response:
        """Problems in a proposed chain, without saving it (the editor shows them as you type)."""
        from . import engine

        body = ser.PolicyValidateInput(data=request.data)
        body.is_valid(raise_exception=True)
        issues = engine.validate_policy_steps([dict(s) for s in body.validated_data["steps"]])
        return Response({"valid": not issues, "issues": issues})

    @extend_schema(responses={200: dict})
    @action(detail=False, methods=["get"], pagination_class=None)
    def roles(self, request: Request) -> Response:
        """Roles and gate names the editor offers."""
        from . import gates

        return Response({"roles": approval_policies.roles_for_editor(), "gates": gates.known()})
