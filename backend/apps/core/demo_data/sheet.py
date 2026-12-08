"""The summary table and the demo sheet. The sheet (git-ignored ``backups/``) is the one place that
lists the sale codes of the free chassis; it never holds a password."""

from pathlib import Path
from typing import Any

from apps.compliance.models import FitnessCertificate
from apps.core.demo_data import kit, makers
from apps.enforcement.models import EnfAccident, EnfCase
from apps.fleet import qr, qr_services
from apps.fleet.models import ChassisMaster, Registration
from apps.iam.models import User
from apps.licensing.models import Licence
from apps.workflow.models import Application


def summary() -> list[tuple[str, int]]:
    return [
        ("Registrations (active)", Registration.objects.filter(status="ACTIVE").count()),
        ("Fitness certificates (valid)", FitnessCertificate.objects.filter(status="VALID").count()),
        ("Manufacturer licences", Licence.objects.filter(kind="MANUFACTURER").count()),
        ("Model licences", Licence.objects.filter(kind="MODEL").count()),
        ("Garage licences", Licence.objects.filter(kind="GARAGE").count()),
        ("Charging licences", Licence.objects.filter(kind="CHARGING").count()),
        ("Driving licences", Licence.objects.filter(kind="DRIVING").count()),
        ("Learner permits (live)", Licence.objects.filter(kind="LEARNER", status="ACTIVE").count()),
        ("Chassis", ChassisMaster.objects.count()),
        ("Cases", EnfCase.objects.count()),
        ("Accidents", EnfAccident.objects.count()),
        ("Applications", Application.objects.count()),
        ("Staff logins", User.objects.filter(user_type="STAFF").count()),
        ("Citizen logins", User.objects.filter(user_type="CITIZEN").count()),
    ]


def _table(head: tuple[str, ...], rows: list[tuple[Any, ...]]) -> list[str]:
    lines = ["| " + " | ".join(head) + " |", "|" + " --- |" * len(head)]
    lines += ["| " + " | ".join(str(v) for v in row) + " |" for row in rows]
    return [*lines, ""]


def write(path: Path, counts: kit.Counts, registrations: list[Any]) -> None:
    staff = [
        (u.email, ", ".join(sorted(a.role.code for a in u.role_assignments.all())))
        for u in User.objects.filter(email__endswith=f"@{kit.EMAIL_DOMAIN}", user_type="STAFF")
        .prefetch_related("role_assignments__role")
        .order_by("email")
    ]
    citizens = []
    for i in range(counts.owners):
        who = kit.identity(kit.OWNERS + i)
        citizens.append((who.mobile, who.name_en))
    vehicles = []
    for reg in registrations:
        token = qr_services.live_target_token("VEHICLE", reg.vehicle_id)
        vehicles.append(
            (reg.registration_no, reg.vehicle.chassis_no, qr.qr_url(token.token) if token else "-")
        )
    codes = [
        (c.chassis_no, c.manufacturer.name_en, kit.sale_code(c.chassis_no))
        for c in ChassisMaster.objects.filter(chassis_no__startswith="DEMOCH", status="AVAILABLE")
        .exclude(claim_code_hash=None)
        .select_related("manufacturer")
        .order_by("chassis_no")
    ]
    licences = [
        (row.kind, row.licence_no, row.status)
        for row in Licence.objects.order_by("kind", "licence_no")
    ]
    lines = [
        "# Demo sheet",
        "",
        "Invented data. Passwords are not listed: they are `DEMO_STAFF_PASSWORD` in `.env`.",
        "At the first sign-in a new password is asked for (not with `DEMO_KEEP_PASSWORDS=true`),",
        "and staff and manufacturer logins set up an authenticator app.",
        "",
        "## Staff logins (officer portal)",
        "",
        *_table(("Login", "Role"), staff),
        "## Manufacturer logins",
        "",
        *_table(
            ("Login", "Company"),
            [(makers.login_email(i), makers.maker_name(i)[1]) for i in range(counts.makers)],
        ),
        "## Citizen logins (mobile number)",
        "",
        *_table(("Mobile", "Name"), citizens),
        "## Registered e-rickshaws",
        "",
        *_table(("Registration", "Chassis", "QR"), vehicles),
        "## Free chassis and their sale codes",
        "",
        *_table(("Chassis", "Maker", "Sale code"), codes),
        "## Licences",
        "",
        *_table(("Kind", "Number", "Status"), licences),
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")
