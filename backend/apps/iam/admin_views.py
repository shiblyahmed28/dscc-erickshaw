"""Administration API: users, roles, permissions, offices, login history (docs/API.md `iam`).

All endpoints are fail-closed through ``HasPermission`` (``permission_map``); every write goes
through the services, which audit it.
"""

from typing import Any, cast

from django.db.models import Count, Q, QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework import generics, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import HasPermission

from . import filters, scoping, selectors, serializers
from .models import (
    LoginEvent,
    Office,
    Organisation,
    Permission,
    Role,
    User,
    UserRole,
    organisation_kind_of,
)
from .registry import RETIRED_ROLES
from .services import offices as office_services
from .services import organisations as organisation_services
from .services import roles as role_services
from .services import users as user_services
from .services._common import AssignmentInput


def _no_store(response: Response) -> Response:
    response["Cache-Control"] = "no-store"  # carries a one-time password
    return response


def _own_organisation(
    qs: QuerySet[Any], request: Request, field: str = "organisation_id"
) -> QuerySet[Any]:
    """W1.1 delegation: the super admin sees every organisation, any other administrator only
    their own (the City Corporation's also the Committee organisation, X3.4). What is filtered
    out is a 404, never a 403."""
    return scoping.administration_queryset(qs, cast(User, request.user), field)


def _assignment_input(data: dict[str, Any]) -> AssignmentInput:
    return AssignmentInput(
        role_id=data["role_id"],
        scope_type=data.get("scope_type", "ALL"),
        scope_ids=data.get("scope_ids", []),
        valid_from=data.get("valid_from"),
        valid_to=data.get("valid_to"),
    )


# ------------------------------------------------------------------ users


class UserViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [HasPermission]
    permission_map = {
        "list": "page.users",
        "retrieve": "page.users",
        "create": "user.manage",
        "update": "user.manage",
        "partial_update": "user.manage",
        "enable": "user.manage",
        "disable": "user.manage",
        "reset_password": "user.reset_password",
        "resend_setup": "user.reset_password",
    }
    filterset_class = filters.UserFilter
    search_fields = ["email", "full_name_bn", "full_name_en", "job_role"]
    ordering_fields = ["email", "full_name_en", "last_login", "created_at"]
    serializer_class = serializers.UserAdminSerializer

    def get_queryset(self) -> QuerySet[User]:
        return _own_organisation(
            User.objects.filter(user_type="STAFF")
            .select_related("posting_office", "staff_profile", "organisation")
            .prefetch_related("role_assignments__role")
            .order_by("email"),
            self.request,
        )

    @extend_schema(
        request=serializers.UserCreateSerializer, responses={201: serializers.UserAdminSerializer}
    )
    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        ser = serializers.UserCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = dict(ser.validated_data)
        roles = [_assignment_input(r) for r in data.pop("roles")]
        result = user_services.create_staff_user(
            actor=cast(User, request.user),
            roles=roles,
            temporary_password=data.pop("temporary_password") or None,
            **data,
        )
        body = dict(
            serializers.UserAdminSerializer(self.get_queryset().get(pk=result.user.pk)).data
        )
        body["temporary_password"] = result.temporary_password
        return _no_store(Response(body, status=status.HTTP_201_CREATED))

    @extend_schema(
        request=serializers.UserUpdateSerializer, responses=serializers.UserAdminSerializer
    )
    def partial_update(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        target = self.get_object()  # first: another organisation's user is a 404, whatever is sent
        ser = serializers.UserUpdateSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        user = user_services.update_user(
            actor=cast(User, request.user), user=target, changes=dict(ser.validated_data)
        )
        return Response(serializers.UserAdminSerializer(self.get_queryset().get(pk=user.pk)).data)

    update = partial_update

    @extend_schema(
        request=serializers.ActiveChangeSerializer, responses=serializers.UserAdminSerializer
    )
    @action(detail=True, methods=["post"])
    def enable(self, request: Request, pk: str | None = None) -> Response:
        ser = serializers.ActiveChangeSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = user_services.set_active(
            actor=cast(User, request.user),
            user=self.get_object(),
            active=True,
            reason=ser.validated_data["reason"],
        )
        return Response(serializers.UserAdminSerializer(self.get_queryset().get(pk=user.pk)).data)

    @extend_schema(request=serializers.DisableSerializer, responses=serializers.UserAdminSerializer)
    @action(detail=True, methods=["post"])
    def disable(self, request: Request, pk: str | None = None) -> Response:
        ser = serializers.DisableSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = user_services.set_active(
            actor=cast(User, request.user),
            user=self.get_object(),
            active=False,
            reason=ser.validated_data["reason"],
        )
        return Response(serializers.UserAdminSerializer(self.get_queryset().get(pk=user.pk)).data)

    @extend_schema(request=serializers.ResetPasswordSerializer, responses={200: dict})
    @action(detail=True, methods=["post"], url_path="reset-password")
    def reset_password(self, request: Request, pk: str | None = None) -> Response:
        ser = serializers.ResetPasswordSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        password = user_services.reset_password(
            actor=cast(User, request.user),
            user=self.get_object(),
            mode=ser.validated_data["mode"],
            temporary_password=ser.validated_data["temporary_password"] or None,
        )
        return _no_store(Response({"temporary_password": password}))

    @extend_schema(request=None, responses={204: None})
    @action(detail=True, methods=["post"], url_path="resend-setup")
    def resend_setup(self, request: Request, pk: str | None = None) -> Response:
        user_services.resend_setup(actor=cast(User, request.user), user=self.get_object())
        return Response(status=status.HTTP_204_NO_CONTENT)


class UserRolesView(APIView):
    """``GET/POST /iam/users/{id}/roles/``: the user's role assignments."""

    permission_classes = [HasPermission]
    permission_map = {"get": "page.users", "post": "user.manage"}

    def _user(self, pk: str) -> User:
        user = _own_organisation(
            User.objects.filter(pk=pk, user_type="STAFF"), self.request
        ).first()
        if user is None:
            raise NotFound()
        return user

    @extend_schema(responses=serializers.AssignmentSerializer(many=True))
    def get(self, request: Request, pk: str) -> Response:
        rows = self._user(pk).role_assignments.select_related("role").order_by("-created_at")
        return Response(serializers.AssignmentSerializer(rows, many=True).data)

    @extend_schema(
        request=serializers.AssignmentInputSerializer,
        responses={201: serializers.AssignmentSerializer},
    )
    def post(self, request: Request, pk: str) -> Response:
        ser = serializers.AssignmentInputSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        assignment = user_services.add_assignment(
            actor=cast(User, request.user),
            user=self._user(pk),
            item=_assignment_input(dict(ser.validated_data)),
        )
        return Response(
            serializers.AssignmentSerializer(assignment).data, status=status.HTTP_201_CREATED
        )


class UserRoleDetailView(APIView):
    """``PATCH/DELETE /iam/users/{id}/roles/{assignment_id}/`` (DELETE ends the assignment)."""

    permission_classes = [HasPermission]
    permission_map = {"patch": "user.manage", "delete": "user.manage"}

    def _assignment(self, pk: str, assignment_id: str) -> UserRole:
        row = _own_organisation(
            UserRole.objects.select_related("role", "user").filter(
                pk=assignment_id, user_id=pk, user__user_type="STAFF"
            ),
            self.request,
            "user__organisation_id",
        ).first()
        if row is None:
            raise NotFound()
        return row

    @extend_schema(
        request=serializers.AssignmentUpdateSerializer, responses=serializers.AssignmentSerializer
    )
    def patch(self, request: Request, pk: str, assignment_id: str) -> Response:
        ser = serializers.AssignmentUpdateSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        row = user_services.update_assignment(
            actor=cast(User, request.user),
            assignment=self._assignment(pk, assignment_id),
            changes=dict(ser.validated_data),
        )
        return Response(serializers.AssignmentSerializer(row).data)

    @extend_schema(responses={200: serializers.AssignmentSerializer})
    def delete(self, request: Request, pk: str, assignment_id: str) -> Response:
        row = user_services.remove_assignment(
            actor=cast(User, request.user), assignment=self._assignment(pk, assignment_id)
        )
        return Response(serializers.AssignmentSerializer(row).data)


# ------------------------------------------------------------------ roles & permissions


class RoleViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [HasPermission]
    permission_map = {
        "list": "page.roles",
        "retrieve": "page.roles",
        "create": "role.manage",
        "update": "role.manage",
        "partial_update": "role.manage",
        "destroy": "role.manage",
    }
    serializer_class = serializers.RoleSerializer
    search_fields = ["code", "name_bn", "name_en"]
    ordering_fields = ["rank", "code", "name_en"]
    pagination_class = None

    def get_queryset(self) -> QuerySet[Role]:
        # X10.1: a retired role (merged into another) is gone from the list; its row stays history
        qs = Role.objects.exclude(code__in=RETIRED_ROLES)
        user = cast(User, self.request.user)
        if not selectors.is_super_admin(user):
            # an organisation admin sees (and edits) only the roles of their own organisation
            # kind; the City Corporation's also sees the committee roles, to grant them
            qs = qs.filter(organisation_kind__in=selectors.listed_role_kinds(user))
        return qs.annotate(
            user_count=Count(
                "assignments__user",
                distinct=True,
                filter=selectors.valid_today_q("assignments__")
                & Q(assignments__user__is_active=True),
            ),
            permission_count=Count("role_permissions", distinct=True),
        ).order_by("-rank", "code")

    @extend_schema(
        request=serializers.RoleCreateSerializer, responses={201: serializers.RoleSerializer}
    )
    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        ser = serializers.RoleCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        role = role_services.create_role(
            actor=cast(User, request.user),
            code=d["code"],
            name_bn=d["name_bn"],
            name_en=d["name_en"],
            description_bn=d["description_bn"],
            description_en=d["description_en"],
            rank=d["rank"],
            copy_from_id=d["copy_from"],
            permission_codes=d.get("permissions"),
            organisation_kind=d.get("organisation_kind"),
            default_scope_type=d["default_scope_type"],
            default_scope_ids=d["default_scope_ids"],
        )
        return Response(
            serializers.RoleSerializer(self.get_queryset().get(pk=role.pk)).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(request=serializers.RoleUpdateSerializer, responses=serializers.RoleSerializer)
    def partial_update(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        ser = serializers.RoleUpdateSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        role = role_services.update_role(
            actor=cast(User, request.user), role=self.get_object(), changes=dict(ser.validated_data)
        )
        return Response(serializers.RoleSerializer(self.get_queryset().get(pk=role.pk)).data)

    update = partial_update

    def destroy(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        role_services.delete_role(actor=cast(User, request.user), role=self.get_object())
        return Response(status=status.HTTP_204_NO_CONTENT)


class RolePermissionsView(APIView):
    """``GET/PUT /iam/roles/{id}/permissions/``: the permission matrix of one role."""

    permission_classes = [HasPermission]
    permission_map = {"get": "page.roles", "put": "role.manage"}

    def _role(self, pk: str) -> Role:
        qs = Role.objects.filter(pk=pk)
        user = cast(User, self.request.user)
        if not selectors.is_super_admin(user):
            qs = qs.filter(organisation_kind__in=selectors.listed_role_kinds(user))
        role = qs.first()
        if role is None:
            raise NotFound()
        return role

    @extend_schema(responses=serializers.RolePermissionsSerializer)
    def get(self, request: Request, pk: str) -> Response:
        return Response({"codes": role_services.role_permission_codes(self._role(pk))})

    @extend_schema(request=serializers.RolePermissionsSerializer, responses={200: dict})
    def put(self, request: Request, pk: str) -> Response:
        ser = serializers.RolePermissionsSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        role = self._role(pk)
        diff = role_services.set_role_permissions(
            actor=cast(User, request.user), role=role, codes=ser.validated_data["codes"]
        )
        return Response(
            {
                "codes": role_services.role_permission_codes(role),
                "added": diff.added,
                "removed": diff.removed,
            }
        )


class PermissionListView(generics.ListAPIView):
    """``GET /iam/permissions/``: the catalogue (read-only; defined in code)."""

    permission_classes = [HasPermission]
    required_permission = "page.roles"
    serializer_class = serializers.PermissionSerializer
    queryset = Permission.objects.filter(is_active=True).order_by("module", "kind", "code")
    pagination_class = None
    filter_backends: list[Any] = []


# ------------------------------------------------------------------ organisations


class OrganisationViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """``/iam/organisations/``. Everyone who may open the user list sees their own organisation
    (the super admin all of them); only the super admin creates or changes them (W1.1)."""

    permission_classes = [HasPermission]
    permission_map = {
        "list": ("page.users", "page.roles"),
        "retrieve": ("page.users", "page.roles"),
        "create": "org.manage",
        "update": "org.manage",
        "partial_update": "org.manage",
    }
    serializer_class = serializers.OrganisationSerializer
    search_fields = ["code", "name_bn", "name_en"]
    pagination_class = None

    def get_queryset(self) -> QuerySet[Organisation]:
        qs = Organisation.objects.annotate(
            user_count=Count("users", filter=Q(users__is_active=True), distinct=True)
        ).order_by("kind", "code")
        user = cast(User, self.request.user)
        if selectors.is_super_admin(user):
            return qs
        if not user.organisation_id:
            return qs.none()
        return qs.filter(pk__in=[user.organisation_id, *selectors.shared_organisation_ids(user)])

    @extend_schema(
        request=serializers.OrganisationSerializer,
        responses={201: serializers.OrganisationSerializer},
    )
    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        ser = serializers.OrganisationSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        org = organisation_services.create_organisation(
            actor=cast(User, request.user), data=dict(ser.validated_data)
        )
        return Response(
            serializers.OrganisationSerializer(self.get_queryset().get(pk=org.pk)).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(
        request=serializers.OrganisationUpdateSerializer,
        responses=serializers.OrganisationSerializer,
    )
    def partial_update(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        ser = serializers.OrganisationUpdateSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        org = organisation_services.update_organisation(
            actor=cast(User, request.user),
            organisation=self.get_object(),
            changes=dict(ser.validated_data),
        )
        return Response(serializers.OrganisationSerializer(self.get_queryset().get(pk=org.pk)).data)

    update = partial_update


# ------------------------------------------------------------------ offices, login history


class OfficeViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [HasPermission]
    permission_map = {
        # the user form needs the list to pick a posting office, so `page.users` may read it too
        "list": ("page.settings", "page.users"),
        "retrieve": ("page.settings", "page.users"),
        "create": "settings.geo_manage",
        "update": "settings.geo_manage",
        "partial_update": "settings.geo_manage",
    }
    serializer_class = serializers.OfficeSerializer
    search_fields = ["code", "name_bn", "name_en"]
    pagination_class = None

    def get_queryset(self) -> QuerySet[Office]:
        # W1.1 review: offices are DSCC offices; only DSCC users (and the super admin) see them
        qs = Office.objects.order_by("code")
        user = cast(User, self.request.user)
        if selectors.is_super_admin(user) or organisation_kind_of(user) == "DSCC":
            return qs
        return qs.none()

    @extend_schema(
        request=serializers.OfficeSerializer, responses={201: serializers.OfficeSerializer}
    )
    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        ser = serializers.OfficeSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        office = office_services.create_office(
            actor=cast(User, request.user), data=dict(ser.validated_data)
        )
        return Response(serializers.OfficeSerializer(office).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        request=serializers.OfficeUpdateSerializer, responses=serializers.OfficeSerializer
    )
    def partial_update(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        ser = serializers.OfficeUpdateSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        office = office_services.update_office(
            actor=cast(User, request.user),
            office=self.get_object(),
            changes=dict(ser.validated_data),
        )
        return Response(serializers.OfficeSerializer(office).data)

    update = partial_update


class LoginEventListView(generics.ListAPIView):
    """``GET /iam/login-events/``: login history synced from Keycloak (newest first)."""

    permission_classes = [HasPermission]
    required_permission = "audit.view"
    serializer_class = serializers.LoginEventSerializer
    filterset_class = filters.LoginEventFilter

    def get_queryset(self) -> QuerySet[LoginEvent]:
        # W1.1: an administrator sees the logins of their own organisation's users only (events
        # of unknown users are the super admin's)
        qs = LoginEvent.objects.select_related("user").order_by("-at", "-id")
        return _own_organisation(qs, self.request, "user__organisation_id")
