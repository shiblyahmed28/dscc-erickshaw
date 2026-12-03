"""Committee API (X3.4): ``/api/v1/licensing/…``, staff only.

Committees and seats need ``committee.manage`` for all of the city. Rounds are read by the
members of their committee (``page.committee``) and by DSCC and Police officers whose
application scope holds the application (``page.applications``); anything else is a 404. Voting,
deciding and the member-secretary's work need the right permission *and* the seat.
"""

from typing import Any, cast

from drf_spectacular.utils import extend_schema, extend_schema_field
from rest_framework import mixins, status, viewsets
from rest_framework import serializers as s
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core import audit, storage
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import HasPermission, user_has_permission
from apps.iam.models import User
from apps.iam.selectors import effective_access
from apps.workflow.licence_views import StaffLicenceApplicationSerializer, review_payload

from . import committee_documents, committees, selectors
from .appointment_serializers import person_name
from .appointment_views import _uuid
from .enums import (
    AppointmentPurpose,
    AppointmentStatus,
    CommitteeRole,
    RoundStatus,
    VoteChoice,
)
from .models import (
    Appointment,
    ChecklistRun,
    Committee,
    CommitteeMembership,
    CommitteeRound,
)
from .serializers import FileLinkSerializer

MANAGE = "committee.manage"
PAGE = "page.committee"
READ = (PAGE, "page.applications")


# ------------------------------------------------------------------ shapes


class CommitteeSeatSerializer(s.ModelSerializer):
    user_id = s.UUIDField(read_only=True)
    name = s.SerializerMethodField()
    email = s.CharField(source="user.email", read_only=True)
    organisation_kind = s.SerializerMethodField()

    class Meta:
        model = CommitteeMembership
        fields = ["id", "user_id", "name", "email", "organisation_kind", "role", "from_at", "to_at"]
        read_only_fields = fields

    def get_name(self, obj: CommitteeMembership) -> str:
        return person_name(obj.user)

    def get_organisation_kind(self, obj: CommitteeMembership) -> str:
        org = obj.user.organisation
        return org.kind if org else ""


class CommitteeSerializer(s.ModelSerializer):
    members = s.SerializerMethodField()

    class Meta:
        model = Committee
        fields = ["id", "name_bn", "name_en", "purpose", "is_active", "members"]
        # the service refuses a second active committee of a purpose with its own message (409)
        validators: list[Any] = []

    @extend_schema_field(CommitteeSeatSerializer(many=True))
    def get_members(self, obj: Committee) -> Any:
        seats = (
            obj.memberships.filter(to_at__isnull=True)
            .select_related("user__organisation")
            .order_by("from_at", "created_at")
        )
        return CommitteeSeatSerializer(seats, many=True).data


class CommitteeSeatInput(s.Serializer):
    user = s.UUIDField()
    role = s.ChoiceField(choices=CommitteeRole.choices)


class CommitteeCandidate(s.Serializer):
    id = s.UUIDField()
    name = s.CharField()
    email = s.CharField()
    organisation_kind = s.CharField()
    can_chair = s.BooleanField()
    can_be_secretary = s.BooleanField()


class _RoundApplication(s.Serializer):
    id = s.UUIDField()
    application_no = s.CharField()
    type = s.CharField()
    state = s.CharField()
    applicant_bn = s.CharField()
    applicant_en = s.CharField()


class _RoundCommittee(s.Serializer):
    id = s.UUIDField()
    name_bn = s.CharField()
    name_en = s.CharField()


class CommitteeRoundSerializer(s.ModelSerializer):
    application = s.SerializerMethodField()
    committee = s.SerializerMethodField()
    my_vote = s.SerializerMethodField()

    class Meta:
        model = CommitteeRound
        fields = [
            "id",
            "application",
            "committee",
            "purpose",
            "number",
            "status",
            "decision",
            "opened_at",
            "decided_at",
            "my_vote",
        ]
        read_only_fields = fields

    @extend_schema_field(_RoundApplication)
    def get_application(self, obj: CommitteeRound) -> dict[str, str]:
        app = obj.application
        person = app.applicant_person
        return {
            "id": str(app.pk),
            "application_no": app.application_no,
            "type": app.type,
            "state": app.state,
            "applicant_bn": person.name_bn if person else "",
            "applicant_en": person.name_en if person else "",
        }

    @extend_schema_field(_RoundCommittee(allow_null=True))
    def get_committee(self, obj: CommitteeRound) -> dict[str, str] | None:
        c = obj.committee
        return {"id": str(c.pk), "name_bn": c.name_bn, "name_en": c.name_en} if c else None

    def get_my_vote(self, obj: CommitteeRound) -> str:
        user = self.context["request"].user
        return next((v.choice for v in obj.votes.all() if v.member_id == user.pk), "")


class _RoundMember(s.Serializer):
    user = s.UUIDField()
    name_bn = s.CharField()
    name_en = s.CharField()
    role = s.CharField(allow_blank=True)
    counted = s.BooleanField()
    choice = s.CharField(allow_blank=True)
    remarks = s.CharField(allow_blank=True)


class _RoundQuorum(s.Serializer):
    percent = s.IntegerField()
    members = s.IntegerField()
    needed = s.IntegerField()
    voted = s.IntegerField()
    met = s.BooleanField()
    counts = s.DictField(child=s.IntegerField())


class _RoundRights(s.Serializer):
    vote = s.BooleanField()
    decide = s.BooleanField()
    secretary = s.BooleanField()
    visit = s.BooleanField()


class _RoundFile(s.Serializer):
    id = s.UUIDField()
    file_id = s.UUIDField()
    name = s.CharField()


class _RoundVisit(s.Serializer):
    id = s.UUIDField()
    status = s.CharField()
    date = s.DateField()
    start_time = s.TimeField(allow_null=True)
    location = s.CharField(allow_blank=True)


class _RoundChecklist(s.Serializer):
    id = s.UUIDField()
    kind = s.CharField()
    status = s.CharField()
    result = s.CharField(allow_blank=True)


class _RoundBlocker(s.Serializer):
    gate = s.CharField()
    message_bn = s.CharField()
    message_en = s.CharField()


class CommitteeRoundDetailSerializer(CommitteeRoundSerializer):
    needs_quota = s.SerializerMethodField()
    quota = s.IntegerField(read_only=True, allow_null=True)
    blockers = s.SerializerMethodField()
    my_remarks = s.SerializerMethodField()
    decision_remarks = s.CharField(read_only=True)
    members = s.SerializerMethodField()
    quorum = s.SerializerMethodField()
    can = s.SerializerMethodField()
    attachments = s.SerializerMethodField()
    visits = s.SerializerMethodField()
    checklists = s.SerializerMethodField()
    review = s.SerializerMethodField()

    class Meta(CommitteeRoundSerializer.Meta):
        fields = [
            *CommitteeRoundSerializer.Meta.fields,
            "needs_quota",
            "quota",
            "blockers",
            "my_remarks",
            "decision_remarks",
            "members",
            "quorum",
            "can",
            "attachments",
            "visits",
            "checklists",
            "review",
        ]
        read_only_fields = fields

    def get_needs_quota(self, obj: CommitteeRound) -> bool:
        return committees.needs_quota(obj)

    @extend_schema_field(_RoundBlocker(many=True))
    def get_blockers(self, obj: CommitteeRound) -> list[dict[str, Any]]:
        """What still stops an approval of this round (the stage's gates)."""
        from apps.workflow import approvals

        if obj.status != RoundStatus.OPEN or obj.step.status != "ACTIVE":
            return []
        return approvals.gate_failures(obj.application, obj.step)

    def get_my_remarks(self, obj: CommitteeRound) -> str:
        user = self.context["request"].user
        return next((v.remarks for v in obj.votes.all() if v.member_id == user.pk), "")

    @extend_schema_field(_RoundMember(many=True))
    def get_members(self, obj: CommitteeRound) -> list[dict[str, Any]]:
        """As kept with the decision; before it, who sits now and how each voted so far."""
        kept = obj.summary.get("list", [])
        rows = kept if obj.summary else committees.snapshot(obj, {})["list"]
        return [
            {
                "user": r["user"],
                "name_bn": r["name"]["bn"],
                "name_en": r["name"]["en"],
                "role": r["role"],
                "counted": r["counted"],
                "choice": r["choice"],
                "remarks": r["remarks"],
            }
            for r in rows
        ]

    @extend_schema_field(_RoundQuorum)
    def get_quorum(self, obj: CommitteeRound) -> dict[str, Any]:
        if obj.summary:
            keys = ("percent", "members", "needed", "voted", "met", "counts")
            return {k: obj.summary[k] for k in keys}
        return committees.tally(obj)

    @extend_schema_field(_RoundRights)
    def get_can(self, obj: CommitteeRound) -> dict[str, bool]:
        user = self.context["request"].user
        seat = committees.seat_of(user, obj.committee_id)
        is_open = obj.status == RoundStatus.OPEN and obj.step.status == "ACTIVE"
        role = seat.role if seat else ""
        secretary = (
            role == CommitteeRole.SECRETARY
            and obj.status != RoundStatus.CANCELLED
            and user_has_permission(user, committees.SECRETARY)
        )
        return {
            "vote": is_open and seat is not None and user_has_permission(user, committees.VOTE),
            "decide": is_open
            and role == CommitteeRole.CHAIR
            and user_has_permission(user, committees.DECIDE),
            "secretary": secretary,
            "visit": secretary and committees.may_set_visit(obj),
        }

    @extend_schema_field(_RoundFile(many=True))
    def get_attachments(self, obj: CommitteeRound) -> list[dict[str, str]]:
        return [
            {"id": str(a.pk), "file_id": str(a.file_id), "name": a.file.original_name}
            for a in obj.attachments.select_related("file")
        ]

    @extend_schema_field(_RoundVisit(many=True))
    def get_visits(self, obj: CommitteeRound) -> Any:
        rows = Appointment.objects.filter(
            application_id=obj.application_id, purpose=AppointmentPurpose.FACTORY_VISIT
        ).order_by("date", "created_at")
        return _RoundVisit(
            [
                {
                    "id": a.pk,
                    "status": a.status,
                    "date": a.date,
                    "start_time": a.start_time,
                    "location": a.location or (a.place.name_bn if a.place else ""),
                }
                for a in rows.select_related("place")
            ],
            many=True,
        ).data

    @extend_schema_field(_RoundChecklist(many=True))
    def get_checklists(self, obj: CommitteeRound) -> list[dict[str, str]]:
        rows = ChecklistRun.objects.filter(application_id=obj.application_id).select_related(
            "template"
        )
        return [
            {"id": str(r.pk), "kind": r.template.kind, "status": r.status, "result": r.result}
            for r in rows.order_by("created_at")
        ]

    @extend_schema_field(StaffLicenceApplicationSerializer)
    def get_review(self, obj: CommitteeRound) -> dict[str, Any]:
        data = review_payload(obj.application)
        data["task"] = None
        return data


class CommitteeVoteInput(s.Serializer):
    choice = s.ChoiceField(choices=VoteChoice.choices)
    remarks = s.CharField(required=False, allow_blank=True, max_length=1000, default="")


class CommitteeDecisionInput(s.Serializer):
    decision = s.ChoiceField(choices=VoteChoice.choices)
    remarks = s.CharField(required=False, allow_blank=True, max_length=1000, default="")
    # X5.2: the model quota, with the approval that needs one (``needs_quota`` of the round)
    quota = s.IntegerField(
        required=False,
        allow_null=True,
        default=None,
        min_value=1,
        max_value=committees.MAX_QUOTA,
    )


class CommitteeVisitInput(s.Serializer):
    date = s.DateField()
    start_time = s.TimeField(required=False, allow_null=True, default=None)
    end_time = s.TimeField(required=False, allow_null=True, default=None)
    location = s.CharField(required=False, allow_blank=True, max_length=255, default="")
    reason = s.CharField(required=False, allow_blank=True, max_length=300, default="")


class CommitteeVisitOutcomeInput(s.Serializer):
    status = s.ChoiceField(choices=[AppointmentStatus.DONE, AppointmentStatus.MISSED])


class CommitteeAttachInput(s.Serializer):
    file = s.UUIDField()


# ------------------------------------------------------------------ views


def _manage_all(request: Request) -> None:
    if not effective_access(request.user).is_all(MANAGE):
        raise PermissionDenied()


class CommitteeViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Committees and their seats (Administration)."""

    permission_classes = [HasPermission]
    permission_map = {
        "list": MANAGE,
        "create": MANAGE,
        "partial_update": MANAGE,
        "members": MANAGE,
        "end": MANAGE,
    }
    serializer_class = CommitteeSerializer

    def get_queryset(self) -> Any:
        return Committee.objects.all().order_by("purpose", "-is_active", "name_en")

    def list(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        _manage_all(request)
        return super().list(request, *args, **kwargs)

    def _out(self, committee: Committee, code: int = 200) -> Response:
        return Response(CommitteeSerializer(committee).data, status=code)

    @extend_schema(request=CommitteeSerializer, responses={201: CommitteeSerializer})
    def create(self, request: Request) -> Response:
        _manage_all(request)
        body = CommitteeSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        made = committees.save_committee(actor=request.user, request=request, **body.validated_data)
        return self._out(made, status.HTTP_201_CREATED)

    @extend_schema(request=CommitteeSerializer, responses={200: CommitteeSerializer})
    def partial_update(self, request: Request, pk: Any = None) -> Response:
        _manage_all(request)
        committee = self.get_object()
        body = CommitteeSerializer(committee, data=request.data, partial=True)
        body.is_valid(raise_exception=True)
        saved = committees.save_committee(
            actor=request.user, committee=committee, request=request, **body.validated_data
        )
        return self._out(saved)

    @extend_schema(request=CommitteeSeatInput, responses={201: CommitteeSerializer})
    @action(detail=True, methods=["post"])
    def members(self, request: Request, pk: Any = None) -> Response:
        _manage_all(request)
        committee = self.get_object()
        body = CommitteeSeatInput(data=request.data)
        body.is_valid(raise_exception=True)
        committees.add_member(
            actor=request.user,
            committee=committee,
            user_id=body.validated_data["user"],
            role=body.validated_data["role"],
            request=request,
        )
        return self._out(committee, status.HTTP_201_CREATED)

    @extend_schema(request=None, responses={200: CommitteeSerializer})
    @action(detail=True, methods=["post"])
    def end(self, request: Request, pk: Any = None, seat: Any = None) -> Response:
        _manage_all(request)
        committee = self.get_object()
        membership = CommitteeMembership.objects.filter(pk=seat, committee=committee).first()
        if membership is None:
            raise NotFound()
        committees.end_member(actor=request.user, membership=membership, request=request)
        return self._out(committee)


class CommitteeCandidatesView(APIView):
    """Who may be put on a committee."""

    permission_classes = [HasPermission]
    permission_map = {"get": MANAGE}

    @extend_schema(responses={200: CommitteeCandidate(many=True)})
    def get(self, request: Request) -> Response:
        _manage_all(request)
        return Response(
            [
                {
                    "id": str(u.pk),
                    "name": person_name(u),
                    "email": u.email,
                    "organisation_kind": u.organisation.kind if u.organisation else "",
                    "can_chair": user_has_permission(u, committees.DECIDE),
                    "can_be_secretary": user_has_permission(u, committees.SECRETARY),
                }
                for u in committees.seat_candidates()
            ]
        )


class CommitteeRoundViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    """``GET ?status=&application=``: the rounds the user may read."""

    permission_classes = [HasPermission]
    permission_map = {
        "list": READ,
        "retrieve": READ,
        "minutes": READ,
        "vote": committees.VOTE,
        "decide": committees.DECIDE,
        "visit": committees.SECRETARY,
        "visit_outcome": committees.SECRETARY,
        "attachments": committees.SECRETARY,
        "close": committees.SECRETARY,
    }
    serializer_class = CommitteeRoundSerializer

    def get_serializer_class(self) -> Any:
        if self.action == "list":
            return CommitteeRoundSerializer
        return CommitteeRoundDetailSerializer

    def get_queryset(self) -> Any:
        if getattr(self, "swagger_fake_view", False):  # the schema generator has no user
            return CommitteeRound.objects.none()
        qs = selectors.committee_rounds(self.request.user).prefetch_related("votes")
        if self.action == "list":
            params = self.request.query_params
            if params.get("status"):
                qs = qs.filter(status=params["status"])
            if params.get("application"):
                qs = qs.filter(application_id=_uuid(params["application"], "application"))
        return qs.order_by("-opened_at", "-number")

    def _out(self, round_: CommitteeRound, code: int = 200) -> Response:
        # not scoped again: the write checked the seat, and it may have ended the reach
        fresh = (
            CommitteeRound.objects.select_related(
                "committee", "application__applicant_person", "step"
            )
            .prefetch_related("votes")
            .get(pk=round_.pk)
        )
        context = self.get_serializer_context()
        return Response(CommitteeRoundDetailSerializer(fresh, context=context).data, status=code)

    @extend_schema(request=CommitteeVoteInput, responses={200: CommitteeRoundDetailSerializer})
    @action(detail=True, methods=["post"])
    def vote(self, request: Request, pk: Any = None) -> Response:
        round_ = self.get_object()
        body = CommitteeVoteInput(data=request.data)
        body.is_valid(raise_exception=True)
        committees.vote(
            actor=cast(User, request.user),
            round=round_,
            request=request,
            **body.validated_data,
        )
        return self._out(round_)

    @extend_schema(request=CommitteeDecisionInput, responses={200: CommitteeRoundDetailSerializer})
    @action(detail=True, methods=["post"])
    def decide(self, request: Request, pk: Any = None) -> Response:
        round_ = self.get_object()
        body = CommitteeDecisionInput(data=request.data)
        body.is_valid(raise_exception=True)
        committees.decide(actor=request.user, round=round_, request=request, **body.validated_data)
        return self._out(round_)

    @extend_schema(request=CommitteeVisitInput, responses={200: CommitteeRoundDetailSerializer})
    @action(detail=True, methods=["post"])
    def visit(self, request: Request, pk: Any = None) -> Response:
        round_ = self.get_object()
        body = CommitteeVisitInput(data=request.data)
        body.is_valid(raise_exception=True)
        d = body.validated_data
        committees.schedule_visit(
            actor=request.user,
            round=round_,
            day=d["date"],
            start_time=d["start_time"],
            end_time=d["end_time"],
            location=d["location"],
            reason=d["reason"],
            request=request,
        )
        return self._out(round_)

    @extend_schema(
        request=CommitteeVisitOutcomeInput, responses={200: CommitteeRoundDetailSerializer}
    )
    @action(detail=True, methods=["post"])
    def visit_outcome(self, request: Request, pk: Any = None) -> Response:
        round_ = self.get_object()
        body = CommitteeVisitOutcomeInput(data=request.data)
        body.is_valid(raise_exception=True)
        committees.record_visit(actor=request.user, round=round_, **body.validated_data)
        return self._out(round_)

    @extend_schema(request=CommitteeAttachInput, responses={201: CommitteeRoundDetailSerializer})
    @action(detail=True, methods=["post"])
    def attachments(self, request: Request, pk: Any = None) -> Response:
        round_ = self.get_object()
        body = CommitteeAttachInput(data=request.data)
        body.is_valid(raise_exception=True)
        committees.attach(
            actor=request.user,
            round=round_,
            file_id=body.validated_data["file"],
            request=request,
        )
        return self._out(round_, status.HTTP_201_CREATED)

    @extend_schema(request=None, responses={200: CommitteeRoundDetailSerializer})
    @action(detail=True, methods=["post"])
    def close(self, request: Request, pk: Any = None) -> Response:
        round_ = self.get_object()
        committees.close(actor=request.user, round=round_, request=request)
        return self._out(round_)

    @extend_schema(responses={200: FileLinkSerializer})
    @action(detail=True, methods=["get"])
    def minutes(self, request: Request, pk: Any = None) -> Response:
        round_ = self.get_object()
        if round_.status not in (RoundStatus.DECIDED, RoundStatus.CLOSED):
            raise BusinessRuleError.from_code("ROUND_NOT_DECIDED")
        # made without an owner: a file's uploader may always download it, a seat may end
        file = round_.minutes_file or committee_documents.make_minutes(
            round_id=round_.pk, actor=None
        )
        if file is None:
            raise NotFound()
        url, expires = storage.presign_get(file.object_key, file.original_name)
        audit.record(
            actor=request.user,
            action=AuditAction.EXPORT,
            entity="licensing.committee_round",
            entity_id=round_.pk,
            after={"document": "minutes_pdf"},
            request=request,
        )
        return Response({"url": url, "expires_at": expires.isoformat()})
