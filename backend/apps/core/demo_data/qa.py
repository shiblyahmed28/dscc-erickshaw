"""X18 §2: the records the QA tests need and the demonstration set does not make. Used by
``seed_qa`` only. Everything goes through the real services; each function is safe to run again and
returns how many records it made."""

from datetime import time, timedelta
from typing import Any

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.core import rules
from apps.core.demo_data import accounts, kit, makers, vehicles
from apps.core.demo_data.numbers import demo_mobile
from apps.fleet import chassis_services, protection
from apps.fleet.enums import ChassisApproval, ChassisStatus, FreezeReason
from apps.fleet.models import ApprovedModel, ChassisMaster
from apps.iam import contact, keycloak_admin
from apps.iam.enums import UserType
from apps.iam.models import User
from apps.iam.services import citizen_accounts
from apps.licensing import appointments
from apps.licensing.enums import AppointmentPurpose
from apps.licensing.models import AppointmentPlace
from apps.police import services as police_services
from apps.police.models import InspectionPlace, PoliceDivision
from apps.tags import chips, simulator
from apps.tags.enums import TagKind
from apps.tags.models import ChipAllocation, TagBatch
from apps.workflow.models import Application

# index blocks of the QA people (the demo set uses 1000 to 4999 and 5000 for staff)
LIMIT, STATES, BARE = 6000, 6100, 6200
# a new registration left waiting at each step a person has to act on
STOPS = (
    vehicles.UNPAID,
    "INSPECTION",
    "COUNTERSIGN",
    "VERIFICATION",
    "FINAL_APPROVAL",
    "COLLECTION",
)
SLOT_DAYS = 14
TAGS_PER_KIND = 20
CHIPS_ALLOCATED = 5
EMAIL_ONLY = "qa.citizen.email@qa.example"


def chassis_states(actor: Any) -> int:
    """One free, blocked, frozen and rejected chassis (USED, RESERVED and sold ones are demo)."""
    maker = makers.makers(1)[0]
    made = 0
    for label in ("FREE", "BLOCKED", "FROZEN"):
        with transaction.atomic():
            row, new = makers.chassis(actor, maker, f"QACH{label}")
            if new and label == "BLOCKED":
                chassis_services.block_chassis(actor=actor, chassis=row, reason="QA seed")
            elif new and label == "FROZEN":
                protection.freeze(
                    chassis_id=row.pk,
                    reason=FreezeReason.FAILED_ATTEMPTS,
                    actor=actor,
                    alert=False,
                )
        made += new
    if not ChassisMaster.objects.filter(chassis_no="QACHREJECTED").exists():
        model = ApprovedModel.objects.filter(manufacturer=maker).order_by("created_at")[0]
        chassis_services.create_chassis(
            actor=actor,
            manufacturer_id=maker.pk,
            chassis_no="QACHREJECTED",
            motor_no="M-QACHREJECTED",
            model=model.model_name,
            seat_capacity=model.passenger_capacity,
            approval_status=ChassisApproval.REJECTED,
        )
        made += 1
    return made


def tags(actor: Any) -> int:
    """A batch of simulated tags of every kind, and chips given to the first manufacturer."""
    made = 0
    for kind in TagKind.values:
        if not TagBatch.objects.filter(kind=kind, simulated=True).exists():
            simulator.make_batch(actor=actor, kind=kind, quantity=TAGS_PER_KIND)
            made += TAGS_PER_KIND
    maker = makers.makers(1)[0]
    if not ChipAllocation.objects.filter(manufacturer=maker).exists():
        model = ApprovedModel.objects.filter(manufacturer=maker).order_by("created_at")[0]
        allocation = chips.create_allocation(
            actor=actor, maker=maker, model=model, quantity=CHIPS_ALLOCATED, note="QA seed"
        )
        chips.hand_over(actor=actor, allocation=allocation)
        chips.receive(actor=actor, maker=maker, allocation=allocation)
    return made


def _bare_account(*, email: str = "", mobile: str = "", name: str) -> int:
    """A signed-up citizen with no person, application or anything else."""
    phone = contact.normalise_mobile(mobile) if mobile else ""
    address = email or contact.placeholder_email(phone)
    if User.objects.filter(email__iexact=address).exists():
        return 0
    sub = keycloak_admin.create_user(
        username=email or contact.local_mobile(phone),
        email=email,
        first_name=name,
        email_verified=bool(email),
        password=settings.DEMO_STAFF_PASSWORD,
    )
    keycloak_admin.mark_citizen(sub)
    user = User(
        keycloak_sub=sub,
        user_type=UserType.CITIZEN,
        email=address,
        phone=phone,
        full_name_bn=name,
        full_name_en=name,
    )
    user.set_unusable_password()
    user.save()
    return 1


def _account_of(actor: Any, index: int) -> None:
    """The login of a QA person who applied at the counter, with the test password."""
    person = kit.person(actor, index, as_owner=True)
    citizen_accounts.ensure_counter_account(actor=actor, person=person)
    account = User.objects.filter(person=person, user_type=UserType.CITIZEN).first()
    if account is not None and account.keycloak_sub:
        accounts.set_password(account)


def citizens(actor: Any) -> int:
    """One with nothing, one with only an e-mail address, one at the per-NID limit and one
    waiting at each step of a new registration. (Unpaid fines: the demo owners have them.)"""
    made = _bare_account(mobile=demo_mobile(BARE), name="QA Citizen With Nothing")
    made += _bare_account(email=EMAIL_ONLY, name="QA Citizen E-mail Only")
    places = vehicles.licensed_garages()
    maker = makers.makers(1)[0]
    jobs = [(LIMIT, n, vehicles.UNPAID) for n in range(rules.nid_limit().limit)]
    jobs += [(STATES + n, 0, stop) for n, stop in enumerate(STOPS)]
    for n, (index, held, stop) in enumerate(jobs):
        person = kit.find_person(index)
        if (
            person is not None
            and Application.objects.filter(type="NEW", applicant_person=person).count() > held
        ):
            continue
        with transaction.atomic():
            chassis, _ = makers.chassis(actor, maker, f"QAAPP{n + 1:04d}")
            if chassis.status != ChassisStatus.AVAILABLE:
                raise RuntimeError(f"chassis {chassis.chassis_no} is already taken")
            vehicles.application(actor, index, chassis, places[n % len(places)], stop_at=stop)
        _account_of(actor, index)
        made += 1
    return made


def slots(actor: Any) -> int:
    """Police inspection slots and DSCC appointment slots for the next two weeks."""
    first = timezone.localdate() + timedelta(days=1)
    days = [first + timedelta(days=n) for n in range(SLOT_DAYS)]
    made = 0
    for division in PoliceDivision.objects.filter(is_active=True):
        place = InspectionPlace.objects.filter(division=division, is_active=True).first()
        if place is None:
            place = police_services.save_place(
                actor=actor,
                division=division,
                name_bn=f"কিউএ পরিদর্শন কেন্দ্র {division.name_bn}",
                name_en=f"QA inspection place {division.name_en}",
            )
        made += len(
            police_services.publish_slots(
                actor=actor,
                place=place,
                dates=days,
                start_time=time(10),
                end_time=time(13),
                capacity=10,
            )
        )
    office = AppointmentPlace.objects.filter(name_en="QA appointment office").first()
    if office is None:
        office = appointments.save_place(
            actor=actor,
            name_bn="কিউএ সাক্ষাৎকার কার্যালয়",
            name_en="QA appointment office",
            purposes=list(AppointmentPurpose.values),
        )
    if not office.slots.filter(date__gte=first).exists():
        made += len(
            appointments.publish_slots(
                actor=actor,
                place=office,
                date_from=days[0],
                date_to=days[-1],
                weekdays=range(7),
                times=[(time(10), time(11)), (time(14), time(15))],
                capacity=5,
            )
        )
    return made
