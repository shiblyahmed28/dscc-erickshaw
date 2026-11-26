"""List citizen accounts that share a mobile number (W2.1 follow-up).

Migration ``iam 0011`` makes a citizen's mobile number unique. On a database that already holds
citizens, run this first: it prints the numbers used by more than one account (the number is
masked) so an officer can decide which account keeps it. It changes nothing.
"""

from typing import Any

from django.core.management.base import BaseCommand
from django.db.models import Count

from apps.iam.models import User


class Command(BaseCommand):
    help = "List mobile numbers used by more than one citizen account (read-only)."

    def handle(self, *args: Any, **options: Any) -> None:
        dupes = list(
            User.objects.filter(user_type="CITIZEN")
            .exclude(phone="")
            .values("phone")
            .annotate(n=Count("id"))
            .filter(n__gt=1)
            .order_by("-n")
        )
        if not dupes:
            self.stdout.write("no duplicate citizen mobile numbers")
            return
        for row in dupes:
            phone = str(row["phone"])
            self.stdout.write(f"••••{phone[-4:]}: {row['n']} accounts")
        self.stdout.write(f"{len(dupes)} number(s) are used by more than one account")
