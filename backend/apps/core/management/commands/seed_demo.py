"""Dev/demonstration only (X10.4): the demo data set (``make demo-seed``, compose profile
``demo``). Run it after the masters and the administrators exist; safe to run again.

It refuses on a production build (``DEBUG`` off) unless ``ALLOW_DEMO_SEED`` is on, and always
needs ``PAYMENT_MODE=mock`` (the fees are paid by the mock channel) and ``DEMO_STAFF_PASSWORD``.
It sends nothing to anybody and prints no password or code.
"""

from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db.models import Q
from django.test import override_settings

from apps.core.demo_data import (
    accounts,
    cases,
    drivers,
    garages,
    kit,
    makers,
    pending,
    sheet,
    vehicles,
)
from apps.core.demo_data.numbers import DEMO_MOBILE_PREFIX
from apps.iam.models import User
from apps.person.models import Person
from apps.ride import demo as ride_demo

MASTERS = ("seed_fees", "seed_policies", "seed_checklist", "seed_checklist_templates")
COMMITTEE_ROLES = ("committee_chair", "committee_member")


class Command(BaseCommand):
    help = "Load the demonstration data set through the real services (dev/demo installs only)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--scale", type=float, default=1.0, help="multiply every count")
        parser.add_argument("--sheet", default="", help="where to write the demo sheet")
        parser.add_argument(
            "--reset", action="store_true", help="delete the demo records first (development only)"
        )
        parser.add_argument("--yes", action="store_true", help="do not ask before --reset")

    def handle(self, *args: Any, **options: Any) -> None:
        self._guard()
        if not 0 < options["scale"] <= 1:
            raise CommandError("--scale is a share of the full set: above 0, at most 1")
        if options["reset"]:
            self._reset(confirmed=options["yes"])
        counts = kit.Counts.scaled(options["scale"])
        for name in MASTERS:
            call_command(name, verbosity=0)
        actor = self._admin()
        made = ride_demo.seed(actor)  # RD1.1
        self._done("ride tariff, area and landmarks", sum(made.values()))
        with kit.quiet():
            self._seed(actor, counts)
        registrations = vehicles.registrations(counts)
        path = Path(options["sheet"] or Path(settings.DEMO_SHEET_DIR) / "demo-sheet.md")
        try:
            sheet.write(path, counts, registrations)
        except OSError as exc:
            raise CommandError(
                f"the data is in, but the demo sheet could not be written to {path} "
                f"({exc.strerror}): make the folder writable for uid 1000 and run again"
            ) from exc
        self.stdout.write("")
        for label, number in sheet.summary():
            self.stdout.write(f"  {label:<32}{number:>6}")
        self.stdout.write(self.style.SUCCESS(f"seed_demo: done; demo sheet: {path}"))

    # ------------------------------------------------------------------ the stages

    def _seed(self, actor: User, counts: kit.Counts) -> None:
        self._done("committee staff", accounts.staff(actor, COMMITTEE_ROLES))
        seat = makers.seats(
            actor,
            {
                "CHAIR": User.objects.get(email=accounts.staff_email("committee_chair")),
                "SECRETARY": User.objects.get(email=accounts.staff_email("committee_member")),
                "MEMBER": User.objects.get(email=accounts.staff_email("committee_member", 2)),
            },
        )
        made = 0
        for i in range(counts.makers):
            if makers.licensed(actor, i, seat):
                accounts.maker_login(i)
                made += 1
        self._done("manufacturers", made)
        self._done("chassis", makers.stock(actor, counts))
        self._done("staff users", accounts.staff(actor))
        self._done("garages", garages.stock(actor, counts))
        self._done("registrations", vehicles.stock(actor, counts))
        registrations = vehicles.registrations(counts)
        self._done("driving applications", drivers.stock(actor, counts))
        self._done("drivers on vehicles", drivers.assign(actor, counts, registrations))
        filed, accidents = cases.stock(actor, counts, registrations)
        self._done("cases", filed)
        self._done("accidents", accidents)
        self._done("applications in progress", pending.stock(actor, counts, registrations))
        self._done("renewals falling due", pending.renewals_due(registrations))
        self._done("citizen accounts", accounts.citizens(actor, counts))

    def _done(self, name: str, made: int) -> None:
        self.stdout.write(f"seed_demo: {name}: {made} made")

    # ------------------------------------------------------------------ guards

    def _guard(self) -> None:
        if not settings.DEBUG and not settings.ALLOW_DEMO_SEED:
            raise CommandError(
                "this is a production build: set ALLOW_DEMO_SEED=true only on a demonstration "
                "install"
            )
        if settings.PAYMENT_MODE != "mock":
            raise CommandError("the demo set pays its fees by the mock channel: PAYMENT_MODE=mock")
        if len(settings.DEMO_STAFF_PASSWORD) < 12:
            raise CommandError("set DEMO_STAFF_PASSWORD (at least 12 characters) in .env")

    def _admin(self) -> User:
        user = (
            User.objects.filter(
                is_active=True, user_type="STAFF", role_assignments__role__code="super_admin"
            )
            .order_by("email")
            .first()
        )
        if user is None:
            raise CommandError(
                "no super admin: set SUPER_ADMIN_PASSWORD in .env and start the stack again"
            )
        return user

    def _reset(self, *, confirmed: bool) -> None:
        """Delete the records, but only from a development database that holds nothing but demo
        data: history is never deleted piece by piece (AGENTS.md rule 6)."""
        if not settings.DEBUG:
            raise CommandError("--reset never runs on a production build")
        demo = Q(mobile__startswith=DEMO_MOBILE_PREFIX) | Q(
            mobile__startswith=f"+88{DEMO_MOBILE_PREFIX}"
        )
        others = Person.objects.exclude(demo).count()
        if others:
            raise CommandError(
                f"{others} people in this database are not demo people: nothing was deleted"
            )
        if not confirmed and input("Delete all demo records? [y/N] ").strip().lower() != "y":
            raise CommandError("nothing was deleted")
        with override_settings(ALLOW_PURGE=True):
            call_command("purge_demo_data", yes=True, stdout=self.stdout)
