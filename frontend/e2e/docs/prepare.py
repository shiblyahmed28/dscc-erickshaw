"""DOC1: the records the screenshots need on top of the demo data (README.md, "What each shot
shows"). Run by ``stack.sh prepare`` in ``manage.py shell`` of the throwaway ``dscc-shots`` stack,
safe to run again. Prints one JSON line: the ids and logins ``screens.spec.ts`` reads.

Every record is made through the services the screens use (as ``seed_demo`` does). Passwords are
set from ``DEMO_STAFF_PASSWORD`` and never printed.
"""

import json
from datetime import time
from typing import Any

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.compliance import services as fitness
from apps.compliance.models import Inspection
from apps.core import calendar, files, settings_store
from apps.core.demo_data import accounts, kit, makers, vehicles
from apps.core.management.commands.seed_demo import Command
from apps.enforcement.models import EnfCase
from apps.finance import invoices
from apps.finance.models import Invoice, Receipt
from apps.fleet import chassis_services, submissions
from apps.fleet.models import ApprovedModel, ChassisMaster
from apps.iam import keycloak_admin, signatory
from apps.iam.management.commands.seed_sample_signatures import draw_signature
from apps.iam.models import Role, User, UserRole, organisation_of_kind
from apps.iam.services import citizen_accounts, profiles, roles, users
from apps.iam.services._common import AssignmentInput
from apps.geo.models import OpZone
from apps.licensing import appointments
from apps.licensing.models import Appointment, CommitteeRound, Licence
from apps.police import services as police_services
from apps.police.models import InspectionPlace
from apps.workflow import approvals, simulation
from apps.workflow.models import ApprovalTask, Application
from config.celery import app as celery_app

if not (settings.DEBUG and settings.PAYMENT_MODE == "mock" and settings.SMS_PROVIDER == "mock"):
    raise SystemExit("prepare.py runs only on the screenshot stack (mock payment and SMS)")

# our own people: seed_demo uses the index blocks 1000 to 5000
MAIN, BOOKING, DOCUMENTS, COUNTERSIGN = 6001, 6002, 6003, 6004
LIMIT_OWNER = kit.OWNERS  # the first demo owner gets e-rickshaws up to the per-NID limit
LIMIT = 5

# tasks run here, so a record is complete when this script ends; the events stay subscribed, so
# the citizens get their notifications, texts (mock) and e-mails (the mail catcher)
celery_app.conf.task_always_eager = True
admin = Command()._admin()
settings_store.save_current("DEMO_ANY_INSPECTION_DATE", True, group="system", actor=admin)


def free_chassis(number: int) -> ChassisMaster:
    return ChassisMaster.objects.get(chassis_no=makers.used_chassis_no(number))


def garage(position: int) -> Any:
    rows = vehicles.licensed_garages()
    return rows[position % len(rows)]


def apps_of(index: int) -> Any:
    person = kit.find_person(index)
    return Application.objects.filter(type="NEW", applicant_person=person).order_by("created_at")


def citizen(index: int) -> User:
    """The person's account with the demo password, its NID link marked verified."""
    person = kit.find_person(index)
    citizen_accounts.ensure_counter_account(actor=admin, person=person)
    account = User.objects.get(person=person, user_type="CITIZEN")
    accounts.set_password(account)
    application = Application.objects.filter(applicant_person=person).first()
    if application is not None and not account.person_link_verified:
        approvals.verify_citizen_link(actor=admin, application=application)
    account.refresh_from_db()
    return account


# ------------------------------------------------------------------ citizens

# the main citizen: one registered e-rickshaw, a second application whose next fee is due
kit.person(admin, MAIN, as_owner=True, email="shots.citizen@demo.example")
if apps_of(MAIN).count() < 1:
    done = vehicles.application(admin, MAIN, free_chassis(44), garage(0))
    assert done.state == "COLLECTED", done.state
citizen(MAIN)  # the account first, so the second application's messages reach it
if apps_of(MAIN).count() < 2:
    vehicles.application(admin, MAIN, free_chassis(45), garage(1), stop_at=vehicles.UNPAID)
main_unpaid = apps_of(MAIN).last()

# a citizen whose fitness fee is paid: the inspection is theirs to book
kit.person(admin, BOOKING, as_owner=True, email="shots.booking@demo.example")
# their messages are written in English (S-12 of the English run), so the account comes first
citizen_accounts.ensure_counter_account(actor=admin, person=kit.find_person(BOOKING))
User.objects.filter(person=kit.find_person(BOOKING), user_type="CITIZEN").update(
    preferred_language="en"
)
if not apps_of(BOOKING):
    waiting = vehicles.application(
        admin, BOOKING, free_chassis(46), garage(2), stop_at=vehicles.UNPAID
    )
    simulation.pay(waiting, admin)
booking_app = apps_of(BOOKING).last()
citizen(BOOKING)

# an inspection done and waiting for the police countersign
kit.person(admin, COUNTERSIGN, as_owner=True)
if not apps_of(COUNTERSIGN):
    inspected = vehicles.application(
        admin, COUNTERSIGN, free_chassis(48), garage(3), stop_at="INSPECTION"
    )
    simulation.pass_inspection(inspected, admin)
    simulation.advance(inspected, admin)

# the per-NID limit: the owner holds as many e-rickshaws as one NID may
for number in range(40, 40 + LIMIT):
    if apps_of(LIMIT_OWNER).filter(state="COLLECTED").count() >= LIMIT:
        break
    chassis = free_chassis(number)
    if not Application.objects.filter(vehicle__chassis_no=chassis.chassis_no).exists():
        vehicles.application(admin, LIMIT_OWNER, chassis, garage(number))
limit_user = citizen(LIMIT_OWNER)


# ------------------------------------------------------------------ online drafts


def online_draft(user: User, chassis: ChassisMaster, position: int) -> Application:
    """An online application filled up to the declaration (the citizen services the portal uses)."""
    from apps.citizen import services as citizen_services

    found = Application.objects.filter(
        created_by=user, channel="ONLINE", type="NEW", state="FORM_BOUGHT"
    ).first()
    if found is not None and "documents" in (found.form_data or {}):
        return found
    app = found
    if app is None:
        app = citizen_services.start_online_draft(user=user, type="NEW")
        app = citizen_services.mock_pay_form_fee(user=user, application=app)
    where = garage(position)

    def doc(key: str, pdf: bool) -> dict[str, str]:
        made = kit.placeholder(user, "APPLICATION_DOC", key, pdf=pdf)
        return {"key": key, "file_id": str(made.pk)}

    steps: dict[str, Any] = {
        "vehicle": {
            "mode": "new",
            "chassis_master_id": str(chassis.pk),
            "claim_token": chassis_services.claim_token(user_id=user.pk, chassis=chassis),
            "vehicle": {},
        },
        "zone_garage": {
            "op_zone_id": str(where.ward.op_zone_id),
            "garage": {"mode": "existing", "garage_id": str(where.pk)},
        },
        "drivers": {"drivers": [{"shift": "DAY", "who": "owner"}]},
        "documents": {
            "items": [
                doc("nid_copy", True),
                doc("photo", False),
                doc("photo", False),
                doc("signature", False),
            ]
        },
    }
    for step, data in steps.items():
        app, result = citizen_services.save_online_step(
            user=user, application=app, step=step, data=data
        )
        if result.errors:
            raise RuntimeError(f"{step}: {[e.get('code') for e in result.errors]}")
    return app


limit_draft = online_draft(limit_user, free_chassis(49), 4)
kit.person(admin, DOCUMENTS, as_owner=True)
documents_draft = online_draft(citizen(DOCUMENTS), free_chassis(47), 5)


# ------------------------------------------------------------------ staff

STAFF = (
    "dscc_admin",
    "officer",
    "cro",
    "data_entry_operator",
    "collection_desk",
    "police_inspector",
    "police_countersigner",
    "case_officer",
    "committee_chair",
    "committee_member",
    "dl_examiner",
    "garage_inspector",
)


def ready(email: str) -> str:
    """Sign in with the demo password, without an authenticator app (the realm's e2e role)."""
    user = User.objects.get(email=email)
    sub = str(user.keycloak_sub)
    keycloak_admin.assign_realm_role(sub, "mfa-exempt-e2e")
    keycloak_admin.set_required_actions(sub, [])
    accounts.set_password(user)
    return email


staff = {code: ready(accounts.staff_email(code)) for code in STAFF}
staff["manufacturer"] = ready(makers.login_email(0))

# S-32 / S-33: a custom role with a short menu, limited to two zones, and its one officer
LIMITED_ROLE = "zone_help_desk"
LIMITED_EMAIL = f"demo.help.desk@{kit.EMAIL_DOMAIN}"
role = Role.objects.filter(code=LIMITED_ROLE).first()
if role is None:
    role = roles.create_role(
        actor=admin,
        code=LIMITED_ROLE,
        name_bn="অঞ্চল সহায়তা ডেস্ক",
        name_en="Zone Help Desk",
        description_bn="নিজ অঞ্চলের আবেদন ও যান দেখে নাগরিকদের সহায়তা করে",
        description_en="Looks up applications and vehicles of its zones to help citizens",
        organisation_kind="DSCC",
        default_scope_type="OP_ZONE",
        default_scope_ids=[str(z.pk) for z in OpZone.objects.order_by("code")[:2]],
        permission_codes=[
            "page.dashboard",
            "page.applications",
            "application.view",
            "page.vehicles",
            "page.owners",
        ],
    )
if not User.objects.filter(email=LIMITED_EMAIL).exists():
    users.create_staff_user(
        actor=admin,
        email=LIMITED_EMAIL,
        full_name_bn="নাসরিন আক্তার",
        full_name_en="NASRIN AKTER",
        organisation_id=organisation_of_kind("DSCC").pk,
        roles=[
            AssignmentInput(
                role_id=role.pk,
                scope_type="OP_ZONE",
                scope_ids=[str(z.pk) for z in OpZone.objects.order_by("code")[:2]],
            )
        ],
        temporary_password=settings.DEMO_STAFF_PASSWORD,
    )
staff["limited"] = ready(LIMITED_EMAIL)


# ------------------------------------------------------------------ what the officers open


def first_task(step: str, type: str) -> Application | None:
    task = (
        ApprovalTask.objects.filter(status="PENDING", step__code=step, application__type=type)
        .select_related("application")
        .order_by("application__created_at")
        .first()
    )
    return task.application if task else None


# S-10: inspection times to choose from at every inspection place
today = timezone.localdate()
for place in InspectionPlace.objects.filter(is_active=True):
    police_services.publish_slots(
        actor=admin,
        place=place,
        dates=[calendar.add_working_days(today, n) for n in (1, 2, 3)],
        start_time=time(10, 0),
        end_time=time(13, 0),
        capacity=5,
    )

# S-25 and S-26: the maker has two chassis in draft, each holding a place of the model's quota
maker_user = User.objects.get(email=staff["manufacturer"])
maker = submissions.maker_for_user(maker_user)
model = ApprovedModel.objects.filter(manufacturer=maker, status="APPROVED").first()
for number in (9001, 9002):
    chassis_no = f"DEMOCH{number}"
    if ChassisMaster.objects.filter(chassis_no=chassis_no).exists():
        continue
    photo = kit.placeholder(maker_user, "VEHICLE_PHOTO", "chassis-plate")
    submissions.add_chassis(
        actor=maker_user,
        maker=maker,
        chassis_no=chassis_no,
        motor_no=f"M{chassis_no}",
        plate_photo=photo.pk,
        battery={
            "type": "LITHIUM_ION",
            "capacity_ah": 100,
            "voltage_v": 48,
            "brand": "Rahimafrooz",
            "serial_no": f"B{chassis_no}",
            "count": 4,
            "weight_kg": 28,
        },
        model=model.model_name,
        manufacture_year=today.year,
        colour="সবুজ",
        body_type="যাত্রীবাহী",
        length_mm=2800,
        width_mm=1100,
        height_mm=1750,
        controller_no=f"C{chassis_no}",
        speedometer_fitted=True,
        speedometer_no=f"S{chassis_no}",
        speed_limiter_kmh=24,
        horn_db=38,
    )

# their four side photos, so each draft is complete and can be submitted
for chassis in ChassisMaster.objects.filter(chassis_no__in=("DEMOCH9001", "DEMOCH9002")):
    if "photo front" in submissions.missing_for_submit(chassis):
        for view in ("FRONT", "BACK", "LEFT", "RIGHT"):
            photo = kit.placeholder(maker_user, "VEHICLE_PHOTO", view.lower())
            submissions.set_photo(actor=maker_user, chassis=chassis, view=view, file_id=photo.pk)

inspect_app = first_task("INSPECTION", "NEW")
inspector = User.objects.get(email=staff["police_inspector"])
inspection = Inspection.objects.filter(application_id=inspect_app.pk).first()
if inspection is None:
    inspection = fitness.start_inspection(
        actor=inspector, vehicle=inspect_app.vehicle, application_id=inspect_app.pk
    )
    if inspection.invoice is not None and inspection.invoice.status != "PAID":
        invoices.mock_pay(actor=admin, invoice_id=inspection.invoice_id)

garage_app = first_task("SITE_VISIT", "GARAGE_LICENCE")
if not Appointment.objects.filter(application=garage_app).exists():
    appointments.schedule(
        actor=admin,
        application=garage_app,
        purpose="SITE_VISIT",
        officer_ids=[User.objects.get(email=staff["garage_inspector"]).pk],
        day=timezone.localdate(),
        location="গ্যারেজের ঠিকানা",
    )

round_ = (
    CommitteeRound.objects.filter(application__type="MANUFACTURER_LICENCE")
    .exclude(application__state="ISSUED")
    .order_by("-created_at")
    .first()
)

# the fourth demo e-rickshaw: it has a driver and a paid fine, and nothing unpaid
shown = vehicles.registrations(kit.Counts())[3]
unpaid_case = EnfCase.objects.filter(fine_invoice__status="UNPAID").order_by("created_at").first()
paid_app = apps_of(MAIN).first()
receipt = (
    Receipt.objects.filter(payment__invoice__application_id=paid_app.pk)
    .order_by("created_at")
    .first()
)
licence = Licence.objects.filter(kind="DRIVING", status="ACTIVE").order_by("licence_no").first()
done_inspection = (
    Inspection.objects.filter(vehicle=shown.vehicle, completed_at__isnull=False)
    .order_by("-completed_at")
    .first()
)

# D-01 and D-03: a card and a plate of the first registration are printed once (fees by mock)
from apps.licensing.models import ChecklistRun
from apps.reports import cache as report_cache
from apps.reports import services as report_services
from apps.workflow import card_print, plate_print

if signatory.resolve("card") is None:  # a generated sample signature, not a real one
    signer = User.objects.get(email=staff["dscc_admin"])
    image = files.upload(
        actor=admin,
        uploaded_file=SimpleUploadedFile(
            "sample-signature.png", draw_signature("docshots"), "image/png"
        ),
        purpose="STAFF_SIGNATURE",
    )
    profiles.set_signature(actor=admin, user=signer, file_id=image.pk)
    signatory.save(actor=admin, data={kind: str(signer.pk) for kind in signatory.KINDS})
for doc_type, module, print_it in (
    ("CARD", card_print, "print_card"),
    ("PLATE", plate_print, "print_plate"),
):
    if shown.document_prints.filter(doc_type=doc_type).exists():
        continue
    printing = module.status(shown)
    if printing.get("fee_required") and not printing.get("fee_paid"):
        fee = module.create_fee_invoice(actor=admin, registration=shown)
        invoices.mock_pay(actor=admin, invoice_id=fee.pk)
    getattr(module, print_it)(actor=admin, registration=shown)

# D-06: a signed checklist of a garage site visit
checklist_run = (
    ChecklistRun.objects.filter(signed_at__isnull=False, application__type="GARAGE_LICENCE")
    .order_by("signed_at")
    .first()
)

exam_run = (
    ChecklistRun.objects.filter(signed_at__isnull=False, template__kind="DL_EXAM")
    .order_by("signed_at")
    .first()
)

report_services.refresh_kpi_daily()
report_cache.invalidate()


def mobile(index: int) -> str:
    return kit.identity(index).mobile


# S-17: a due that the city's own counter records (the fitness fee belongs to the treasury)
counter_due = (
    Invoice.objects.filter(status="UNPAID", payee__code="DSCC", application_id__isnull=False)
    .order_by("created_at")
    .first()
)
verification_app = first_task("VERIFICATION", "NEW")
# S-18 and S-21: the officer has taken this one, so the decision buttons and "mine" show
officer = User.objects.get(email=staff["officer"])
task = ApprovalTask.objects.get(
    status="PENDING", step__code="VERIFICATION", application=verification_app
)
approvals.claim(actor=officer, task=task)
# its owner, one of seed_demo's applications in progress, signs in to see the tracker
TRACKER = next(
    i
    for i in range(kit.PENDING, kit.PENDING + 4)
    if kit.find_person(i).pk == verification_app.applicant_person_id
)
citizen(TRACKER)

print(
    "DOCSHOTS "
    + json.dumps(
        {
            "staff": staff,
            "citizens": {
                "main": mobile(MAIN),
                "booking": mobile(BOOKING),
                "documents": mobile(DOCUMENTS),
                "limit": mobile(LIMIT_OWNER),
                "tracker": mobile(TRACKER),
                "profile": mobile(LIMIT_OWNER + 1),
            },
            "otherNid": kit.identity(LIMIT_OWNER + 1).nid,
            "lookupNid": kit.identity(LIMIT_OWNER + 2).nid,
            "role": str(role.pk),
            "apps": {
                "mainUnpaid": str(main_unpaid.pk),
                "paid": str(paid_app.pk),
                "counterDue": str(counter_due.application_id),
                "booking": str(booking_app.pk),
                "limitDraft": str(limit_draft.pk),
                "documentsDraft": str(documents_draft.pk),
                "verification": str(verification_app.pk),
                "inspect": str(inspect_app.pk),
                "garageVisit": str(garage_app.pk),
            },
            "inspection": str(inspection.pk),
            "round": str(round_.pk),
            "vehicle": str(shown.vehicle.pk),
            "registration": str(shown.pk),
            "case": str(unpaid_case.pk),
            "caseVehicle": str(unpaid_case.subject_id),
            "receipt": str(receipt.pk),
            "licence": str(licence.pk),
            "doneInspection": str(done_inspection.pk),
            "checklistRun": str(checklist_run.pk),
            "examRun": str(exam_run.pk),
            "verificationTask": str(task.pk),
            "zoneCode": str(OpZone.objects.order_by("code").first().code),
        }
    )
)
