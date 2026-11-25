"""Create the default system roles. Existing roles keep their admin edits unless asked."""

from typing import Any

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.iam import access
from apps.iam.models import Permission, Role, RolePermission
from apps.iam.registry import DEFAULT_ROLES, DSCC_EXCLUDED

ALWAYS_ALL = {"super_admin", "dscc_admin"}  # dscc_admin: every one but DSCC_EXCLUDED


class Command(BaseCommand):
    help = "Create the default staff roles if missing (--add-missing / --reset-defaults)."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--add-missing",
            action="store_true",
            help="Add permissions the defaults now give a system role but the role lacks (after a "
            "release adds permissions). Never removes anything.",
        )
        parser.add_argument(
            "--reset-defaults",
            action="store_true",
            help="Overwrite names, rank and permissions of the system roles with the defaults.",
        )

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        reset = options["reset_defaults"]
        add_missing = options["add_missing"]
        by_code = {p.code: p for p in Permission.objects.filter(is_active=True)}
        created = reset_count = synced = 0
        for definition in DEFAULT_ROLES:
            role = Role.objects.filter(code=definition.code).first()
            is_new = role is None
            if role is None:
                role = Role.objects.create(
                    code=definition.code,
                    name_bn=definition.name_bn,
                    name_en=definition.name_en,
                    description_bn=definition.description_bn,
                    description_en=definition.description_en,
                    rank=definition.rank,
                    is_system=True,
                    organisation_kind=definition.kind,
                    is_org_admin=definition.is_org_admin,
                )
                created += 1
            elif reset:
                role.name_bn, role.name_en = definition.name_bn, definition.name_en
                role.description_bn = definition.description_bn
                role.description_en = definition.description_en
                role.rank, role.is_system, role.is_active = definition.rank, True, True
                role.organisation_kind, role.is_org_admin = definition.kind, definition.is_org_admin
                role.save()
                reset_count += 1
            if is_new or reset:
                self._set_permissions(role, definition.permissions, by_code)
            elif (add_missing or definition.is_org_admin) and role.code not in ALWAYS_ALL:
                # an organisation admin role always gets the permissions a release adds to it
                synced += self._set_permissions(
                    role, definition.permissions, by_code, only_add=True
                )
            elif role.code in ALWAYS_ALL:
                # super_admin always holds every active permission, new ones included; dscc_admin
                # every one except the Police and System settings (W1.2)
                wanted = set(by_code) - (DSCC_EXCLUDED if role.code == "dscc_admin" else set())
                synced += self._set_permissions(role, wanted, by_code, only_add=True)
                if role.code == "dscc_admin":
                    role.role_permissions.filter(permission__code__in=DSCC_EXCLUDED).delete()
        if created or reset_count or synced:
            access.bump_global_version()
        self.stdout.write(
            f"seed_roles: {created} created, {reset_count} reset, "
            f"{synced} grants added to super_admin and dscc_admin"
        )

    @staticmethod
    def _set_permissions(
        role: Role,
        codes: Any,
        by_code: dict[str, Permission],
        *,
        only_add: bool = False,
    ) -> int:
        wanted = {c for c in codes if c in by_code}
        have = set(role.role_permissions.values_list("permission__code", flat=True))
        add = wanted - have
        RolePermission.objects.bulk_create(
            [RolePermission(role=role, permission=by_code[c]) for c in sorted(add)]
        )
        if not only_add:
            role.role_permissions.filter(permission__code__in=have - wanted).delete()
        return len(add)
