"""Officer appeals inbox: list, open one, decide, read the decision letter. Scoped by the
application's zone; the rank rule (a decider must outrank the rejecter) is in ``appeals``."""

from typing import cast

from django.db.models import QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core import storage
from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import HasPermission
from apps.iam.models import User

from . import appeal_serializers as ser
from . import appeals, selectors
from .models import Appeal

DECIDE = "appeal.decide"


def _user(request: Request) -> User:
    return cast(User, request.user)


class AppealViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [HasPermission]
    permission_map = {"list": DECIDE, "retrieve": DECIDE, "decide": DECIDE, "letter": DECIDE}
    serializer_class = ser.AppealSerializer

    def get_queryset(self) -> QuerySet[Appeal]:
        visible = selectors.scope_applications(_user(self.request), DECIDE).values("pk")
        qs = Appeal.objects.select_related(
            "application", "filed_by_person", "rejected_by", "decided_by"
        ).filter(application__in=visible)
        status = self.request.query_params.get("status")
        if status == "pending":
            qs = qs.filter(decision="")
        elif status == "decided":
            qs = qs.exclude(decision="")
        return qs

    @extend_schema(request=ser.DecideSerializer, responses={200: ser.AppealSerializer})
    @action(detail=True, methods=["post"])
    def decide(self, request: Request, pk: str) -> Response:
        body = ser.DecideSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        appeal = appeals.decide_appeal(
            actor=_user(request),
            appeal=self.get_object(),
            decision=body.validated_data["decision"],
            note=body.validated_data["note"],
            request=request,
        )
        fresh = self.get_queryset().get(pk=appeal.pk)
        return Response(self.get_serializer(fresh).data)

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], pagination_class=None)
    def letter(self, request: Request, pk: str) -> Response:
        appeal = self.get_object()
        file = appeal.letter_file
        if file is None:
            raise BusinessRuleError(
                "FILE_NOT_FOUND",
                "সিদ্ধান্তের চিঠি এখনও তৈরি হয়নি।",
                "The decision letter has not been made yet.",
                status=404,
            )
        url, expires = storage.presign_get(file.object_key, file.original_name)
        return Response({"url": url, "expires_at": expires.isoformat()})
