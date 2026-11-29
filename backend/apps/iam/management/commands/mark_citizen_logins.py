"""One-off after the ADR-W-033 upgrade: give the ``citizen`` realm role to the Keycloak logins of
existing citizen accounts, so they are no longer asked to set up an authenticator. Safe to repeat.
A login that looks like staff (see ``keycloak_admin.looks_like_staff_login``) is skipped and keeps
being asked for the code. Prints counts and account ids only (no contacts)."""

from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.iam import keycloak_admin
from apps.iam.enums import UserType
from apps.iam.keycloak_admin import KeycloakAdminError
from apps.iam.models import User


class Command(BaseCommand):
    help = "Mark the Keycloak logins of existing citizens as citizen logins (idempotent)."

    def handle(self, *args: Any, **options: Any) -> None:
        marked = skipped = failed = 0
        citizens = User.objects.filter(user_type=UserType.CITIZEN, keycloak_sub__isnull=False)
        for user in citizens.exclude(keycloak_sub="").order_by("pk").iterator():
            sub = str(user.keycloak_sub)
            try:
                if keycloak_admin.looks_like_staff_login(sub):
                    skipped += 1
                    self.stdout.write(f"skipped {user.pk}: looks like a staff login")
                    continue
                keycloak_admin.mark_citizen(sub)
                marked += 1
            except KeycloakAdminError as exc:
                failed += 1
                self.stderr.write(f"failed {user.pk}: Keycloak answered {exc.status}")
        self.stdout.write(f"citizen logins marked {marked}, skipped {skipped}, failed {failed}")
        if failed and not marked:
            raise CommandError("no citizen login could be marked")
