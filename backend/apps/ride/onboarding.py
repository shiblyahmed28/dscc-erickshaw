"""How a driver joins (spec §3.3), and the checks made again before every "go online" (RD1.2).

The codes: the first goes to the mobile of the driving licence, the second to the mobile of the
e-rickshaw's owner. What a code is about is kept in the cache beside its id, so a code given for
one licence or vehicle can never be used for another."""

from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from apps.compliance.selectors import valid_certificate
from apps.core import audit, city, settings_store
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.messages import message_pair
from apps.enforcement.blocks import unpaid_cases
from apps.fleet.enums import RegistrationStatus, VehicleStatus
from apps.fleet.models import Registration, Vehicle
from apps.fleet.selectors import current_drivers, current_owner
from apps.iam import otp
from apps.iam.contact import ContactError, normalise_mobile
from apps.iam.enums import OtpChannel, OtpPurpose
from apps.licensing.enums import LicenceKind, LicenceStatus
from apps.licensing.models import Licence
from apps.person.models import Person

from . import accounts, selectors, tries
from .account_models import DriverVehicleLink, RideAccount, RideDriver
from .enums import ConsentMethod, DriverStatus

LICENCE, OWNER = "licence", "owner"


@dataclass(frozen=True)
class Reason:
    code: str
    message_bn: str
    message_en: str


def _reason(code: str) -> Reason:
    bn, en = message_pair(code)
    return Reason(code, bn, en)


def _mobile(person: Any) -> str:
    try:
        return normalise_mobile(getattr(person, "mobile", "") or "")
    except ContactError:
        return ""


# ---------------------------------------------------------------- the code of a step
def _proof_key(account: RideAccount, step: str) -> str:
    return f"ride:proof:{step}:{account.pk}"


def _send(
    account: RideAccount,
    step: str,
    purpose: str,
    mobile: str,
    about: dict[str, Any],
    text: str | None = None,
) -> None:
    code = otp.issue(purpose=purpose, channel=OtpChannel.SMS, target=mobile, sms_text=text)
    cache.set(
        _proof_key(account, step),
        {**about, "otp": str(code.pk)},
        int((code.expires_at - timezone.now()).total_seconds()) + 1,
    )


def _prove(account: RideAccount, step: str, purpose: str, code: str) -> dict[str, Any]:
    """What the right code was about. Five wrong codes lock the step for an hour."""
    about = cache.get(_proof_key(account, step))
    if about is None:
        raise BusinessRuleError.from_code("OTP_INVALID")
    # per account and per licence or e-rickshaw: a new account gives no new tries
    what = (account.pk, about.get("licence") or about.get("vehicle"))
    tries.attempt(f"{step}-code", *what)
    otp.verify_id(otp_id=about["otp"], purpose=purpose, code=code)
    cache.delete(_proof_key(account, step))
    tries.clear(f"{step}-code", *what)
    return dict(about)


# ---------------------------------------------------------------- step 1: the driving licence
def licence_problem(licence: Licence) -> Reason | None:
    today = timezone.localdate()
    if licence.status == LicenceStatus.SUSPENDED:
        return _reason("RIDE_LICENCE_SUSPENDED")
    if licence.status == LicenceStatus.EXPIRED or (
        licence.status == LicenceStatus.ACTIVE
        and licence.valid_until is not None
        and licence.valid_until < today
    ):
        return _reason("RIDE_LICENCE_EXPIRED")
    if licence.status != LicenceStatus.ACTIVE or licence.valid_from > today:
        return _reason("RIDE_LICENCE_NOT_VALID")
    return None


def _refuse(reason: Reason) -> BusinessRuleError:
    return BusinessRuleError(reason.code, reason.message_bn, reason.message_en)


def start_licence(*, account: RideAccount, licence_no: str, date_of_birth: Any) -> None:
    """The licence and the birth date must belong together; an unknown licence and a wrong date
    get the same answer. Then a code goes to the mobile on the licence."""
    number = " ".join(licence_no.translate(accounts.BANGLA).upper().split())
    tries.attempt("licence", account.pk, number)
    licence = (
        Licence.objects.select_related("holder_person")
        .filter(kind=LicenceKind.DRIVING, licence_no__iexact=number)
        .first()
    )
    person = licence.holder_person if licence is not None else None
    if licence is None or person is None or person.date_of_birth != date_of_birth:
        raise BusinessRuleError.from_code("RIDE_LICENCE_NO_MATCH")
    tries.forgive("licence", account.pk, number)
    problem = licence_problem(licence)
    if problem is not None:
        raise _refuse(problem)
    mobile = _mobile(person)
    if not mobile:
        raise BusinessRuleError.from_code("RIDE_LICENCE_NO_MOBILE")
    _send(account, LICENCE, OtpPurpose.RIDE_LICENCE, mobile, {"licence": str(licence.pk)})


@transaction.atomic
def _make_driver(account: RideAccount, licence: Licence) -> RideDriver:
    if licence.holder_person_id is None:
        raise BusinessRuleError.from_code("RIDE_LICENCE_NO_MATCH")
    account = accounts.lock_active(account)
    holder = Person.objects.select_for_update().get(pk=licence.holder_person_id)
    driver = (
        RideDriver.objects.select_for_update(of=("self",))
        .select_related("licence")
        .filter(account=account)
        .first()
    )
    if driver is not None and driver.licence.holder_person_id != licence.holder_person_id:
        raise ConflictError.from_code("RIDE_DRIVER_OTHER_PERSON")
    before = {"licence_no": driver.licence.licence_no} if driver is not None else None
    theirs = RideDriver.objects.filter(licence__holder_person=holder).exclude(account=account)
    if theirs.exclude(status=DriverStatus.CLOSED).exists():
        raise ConflictError.from_code("RIDE_LICENCE_IN_USE")  # also under a renewed licence
    if driver is None:
        driver = RideDriver(account=account)
        last = theirs.order_by("-created_at").first()
        if last is not None and last.closed_as in (DriverStatus.SUSPENDED, DriverStatus.REFUSED):
            # leaving and coming back does not undo what an officer decided
            driver.status, driver.reason = last.closed_as, last.reason
            driver.decided_by, driver.decided_at = last.decided_by, last.decided_at
    driver.licence = licence  # a renewed licence replaces the old one; the decision stays
    try:
        with transaction.atomic():
            driver.save()
    except IntegrityError:
        raise ConflictError.from_code("RIDE_LICENCE_IN_USE") from None
    account.person = holder
    if not account.name:
        account.name = holder.name_bn
    account.save(update_fields=["person", "name", "updated_at"])
    audit.record(
        actor=None,
        action=AuditAction.CREATE if before is None else AuditAction.UPDATE,
        entity="ride.driver",
        entity_id=driver.pk,
        before=before,
        after={
            "licence_no": licence.licence_no,
            "account": str(account.pk),
            "status": driver.status,
        },
    )
    decide_by_rule(driver)
    return driver


def finish_licence(*, account: RideAccount, code: str) -> RideDriver:
    about = _prove(account, LICENCE, OtpPurpose.RIDE_LICENCE, code)
    licence = Licence.objects.select_related("holder_person").get(pk=about["licence"])
    problem = licence_problem(licence)
    if problem is not None:
        raise _refuse(problem)
    return _make_driver(account, licence)


# ---------------------------------------------------------------- step 2: the e-rickshaw
def registration_by_number(text: str) -> Registration | None:
    """By the registration number or the plate number, in either script."""
    wanted = " ".join(str(text).split())
    ascii_no = wanted.translate(accounts.BANGLA).upper()
    rows = Registration.objects.select_related("vehicle", "op_zone")
    return (
        rows.filter(registration_no__iexact=ascii_no).first()
        or rows.filter(plate_no_en__iexact=ascii_no).first()
        or rows.filter(plate_no_bn=wanted).first()
    )


def vehicle_problems(registration: Registration) -> list[Reason]:
    vehicle = registration.vehicle
    found = []
    today = timezone.localdate()
    if (
        registration.status != RegistrationStatus.ACTIVE
        or vehicle.status != VehicleStatus.REGISTERED
        or registration.valid_until < today
    ):
        found.append(_reason("RIDE_VEHICLE_NOT_ACTIVE"))
    if vehicle.chassis_records.filter(frozen_at__isnull=False).exists():
        found.append(_reason("RIDE_VEHICLE_HELD"))
    if (
        settings_store.get_value("RIDE_BLOCK_IF_FITNESS_EXPIRED")
        and valid_certificate(vehicle) is None
    ):
        found.append(_reason("RIDE_VEHICLE_NOT_FIT"))
    if (
        settings_store.get_value("RIDE_BLOCK_IF_UNPAID_FINES")
        and unpaid_cases(vehicle=vehicle).exists()
    ):
        found.append(_reason("RIDE_VEHICLE_FINES"))
    if not selectors.zone_in_service(registration.op_zone):
        found.append(_reason("RIDE_VEHICLE_AREA"))
    return found


def _need_driver(account: RideAccount) -> RideDriver:
    driver = RideDriver.objects.select_related("licence").filter(account=account).first()
    if driver is None:
        raise BusinessRuleError.from_code("RIDE_LICENCE_FIRST")
    return driver


def start_vehicle(*, account: RideAccount, number: str) -> DriverVehicleLink | None:
    """The checks, then a code to the owner. The registered driver of the vehicle needs none
    while the setting allows it: the link is made at once and returned."""
    driver = _need_driver(account)
    if driver.status == DriverStatus.SUSPENDED:
        raise BusinessRuleError.from_code("RIDE_DRIVER_SUSPENDED")
    tries.attempt("vehicle", account.pk)  # nobody asks for one number after another
    registration = registration_by_number(number)
    if registration is None:
        raise BusinessRuleError.from_code("RIDE_VEHICLE_UNKNOWN")
    problems = vehicle_problems(registration)
    if problems:
        raise _refuse(problems[0])
    tries.forgive("vehicle", account.pk)
    vehicle = registration.vehicle
    ownership = current_owner(vehicle)
    if ownership is None:
        raise BusinessRuleError.from_code("RIDE_VEHICLE_NOT_ACTIVE")
    owner = ownership.person
    holder_id = driver.licence.holder_person_id
    if owner.pk == holder_id:
        return _link(driver, vehicle, owner, ConsentMethod.OWNER_SELF)
    if settings_store.get_value("RIDE_SKIP_OWNER_OTP_FOR_REGISTERED_DRIVER") and any(
        a.driver_person_id == holder_id for a in current_drivers(vehicle)
    ):
        return _link(driver, vehicle, owner, ConsentMethod.REGISTERED_DRIVER)
    mobile = _mobile(owner)
    if not mobile:
        raise BusinessRuleError.from_code("RIDE_OWNER_NO_MOBILE")
    # an owner is not flooded, whoever asks; one driver does not write to one owner after another
    asked = (vehicle.pk, account.pk)
    tries.attempt("owner-sms", *asked)
    who = accounts.plain_name(getattr(driver.licence.holder_person, "name_en", "")) or "A driver"
    # the code comes first: whatever is shortened, it arrives
    text = (
        f"Code {{code}}. Driver {who[:20].strip()}, licence {driver.licence.licence_no}, "
        f"wants to drive your e-rickshaw {registration.plate_no_en}. "
        "Give the code only if you agree."
    )
    about = {"vehicle": str(vehicle.pk), "owner": str(owner.pk)}
    try:
        _send(account, OWNER, OtpPurpose.RIDE_OWNER, mobile, about, text=text)
    except BusinessRuleError:
        tries.forgive("owner-sms", *asked)  # nothing was sent: it was too soon
        raise
    return None


@transaction.atomic
def _link(driver: RideDriver, vehicle: Any, owner: Any, method: str) -> DriverVehicleLink:
    driver = RideDriver.objects.select_for_update().get(pk=driver.pk)
    days = int(settings_store.get_value("RIDE_VEHICLE_LINK_DAYS"))
    until = timezone.localdate() + timedelta(days=days) if days else None
    link = DriverVehicleLink.objects.filter(
        driver=driver, vehicle=vehicle, revoked_at__isnull=True
    ).first() or DriverVehicleLink(driver=driver, vehicle=vehicle)
    link.owner_person, link.method, link.valid_until = owner, method, until
    link.save()
    audit.record(
        actor=None,
        action=AuditAction.UPDATE,
        entity="ride.driver",
        entity_id=driver.pk,
        after={
            "action": "vehicle_linked",
            "vehicle": str(vehicle.pk),
            "method": method,
            "valid_until": str(until or ""),
        },
    )
    decide_by_rule(driver)
    return link


def finish_vehicle(*, account: RideAccount, code: str) -> DriverVehicleLink:
    driver = _need_driver(account)
    about = _prove(account, OWNER, OtpPurpose.RIDE_OWNER, code)
    vehicle = Vehicle.objects.get(pk=about["vehicle"])
    ownership = current_owner(vehicle)
    if ownership is None or str(ownership.person_id) != about["owner"]:
        raise BusinessRuleError.from_code("OTP_INVALID")  # sold in the last ten minutes
    return _link(driver, vehicle, ownership.person, ConsentMethod.OWNER_OTP)


# ---------------------------------------------------------------- the decision
def open_links(driver: RideDriver) -> Any:
    """The consents that count today: not revoked, not over, from the present owner."""
    rows = DriverVehicleLink.objects.select_related("vehicle").filter(
        driver=driver, revoked_at__isnull=True
    )
    today = timezone.localdate()
    out = []
    for link in rows:
        if link.valid_until is not None and link.valid_until < today:
            continue
        ownership = current_owner(link.vehicle)
        if ownership is not None and ownership.person_id == link.owner_person_id:
            out.append(link)
    return out


def links_of_vehicle(vehicle: Any) -> Any:
    """The consents of the present owner that are not revoked, newest first (a query)."""
    ownership = current_owner(vehicle)
    today = timezone.localdate()
    return (
        DriverVehicleLink.objects.select_related("driver__licence__holder_person")
        .filter(vehicle=vehicle, revoked_at__isnull=True)
        .filter(owner_person=ownership.person_id if ownership else None)
        .filter(Q(valid_until__isnull=True) | Q(valid_until__gte=today))
    )


def decide_by_rule(driver: RideDriver) -> None:
    """With RIDE_DRIVER_AUTO_APPROVE a waiting driver who passes every check is approved. The
    caller holds the lock on the driver's row."""
    if not settings_store.get_value("RIDE_DRIVER_AUTO_APPROVE"):
        return
    if licence_problem(driver.licence) is not None:
        return
    if driver.status == DriverStatus.PENDING and any(
        not link_problems(link) for link in open_links(driver)
    ):
        _set_status(driver, DriverStatus.APPROVED, actor=None, reason="", request=None)


def _set_status(
    driver: RideDriver, status: str, *, actor: Any, reason: str, request: Any
) -> RideDriver:
    before = {"status": driver.status, "reason": driver.reason}
    driver.status, driver.reason = status, reason
    driver.decided_by, driver.decided_at = actor, timezone.now()
    driver.save()
    if status != DriverStatus.APPROVED:
        _offline(driver.pk)
    audit.record(
        actor=actor,
        action={
            DriverStatus.APPROVED: AuditAction.APPROVE,
            DriverStatus.REFUSED: AuditAction.REJECT,
            DriverStatus.SUSPENDED: AuditAction.SUSPEND,
        }.get(DriverStatus(status), AuditAction.UPDATE),
        entity="ride.driver",
        entity_id=driver.pk,
        before=before,
        after={"status": status, "reason": reason},
        request=request,
    )
    name = f"{city.get_city().short_en} Ride"
    more = f"See the app.{accounts.help_line()}"
    text = {
        DriverStatus.APPROVED: f"You are approved as a driver in {name}.",
        DriverStatus.REFUSED: f"Your request to drive in {name} was refused. {more}",
        DriverStatus.SUSPENDED: f"You are suspended as a driver in {name}. {more}",
    }.get(DriverStatus(status))
    if text:
        accounts.text_to(driver.account.mobile, text, "RIDE_DRIVER")
    return driver


# what an officer may do, from which states, and whether a reason is asked
ACTIONS: dict[str, tuple[tuple[str, ...], str]] = {
    "approve": ((DriverStatus.PENDING, DriverStatus.REFUSED), DriverStatus.APPROVED),
    "refuse": ((DriverStatus.PENDING,), DriverStatus.REFUSED),
    "suspend": ((DriverStatus.APPROVED,), DriverStatus.SUSPENDED),
    "reinstate": ((DriverStatus.SUSPENDED,), DriverStatus.APPROVED),
}


@transaction.atomic
def officer_decides(
    *, actor: Any, driver_id: Any, action: str, reason: str, request: Any = None
) -> RideDriver:
    why = accounts.need_reason(reason)
    driver = (
        RideDriver.objects.select_for_update(of=("self",))
        .select_related("account", "licence")
        .get(pk=driver_id)
    )
    allowed, status = ACTIONS[action]
    if driver.status not in allowed:
        raise BusinessRuleError.from_code("RIDE_DRIVER_STATE")
    if status == DriverStatus.APPROVED:
        problem = licence_problem(driver.licence)
        if problem is not None:
            raise _refuse(problem)
    return _set_status(driver, status, actor=actor, reason=why, request=request)


@transaction.atomic
def revoke_link(
    *, link: DriverVehicleLink, actor: Any, reason: str, request: Any = None
) -> DriverVehicleLink:
    """The owner, a counter officer or an administrator ends the consent. Twice is not an error."""
    link = (
        DriverVehicleLink.objects.select_for_update(of=("self",))
        .select_related("driver__account", "vehicle")
        .get(pk=link.pk)
    )
    if link.revoked_at is not None:
        return link
    link.revoked_at, link.revoked_by = timezone.now(), actor
    link.revoke_reason = reason[:300]
    link.save()
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="ride.driver",
        entity_id=link.driver_id,
        after={
            "action": "vehicle_unlinked",
            "vehicle": str(link.vehicle_id),
            "reason": link.revoke_reason,
        },
        request=request,
    )
    _offline(link.driver_id, link.vehicle_id)
    accounts.text_to(
        link.driver.account.mobile,
        f"You may no longer drive an e-rickshaw in {city.get_city().short_en} Ride: its owner's "
        "consent has ended. See the app.",
        "RIDE_DRIVER",
    )
    return link


@transaction.atomic
def close_driver(driver: RideDriver, *, reason: str) -> None:
    """The account is deleted: the consents end and the licence can be used by a new account."""
    now = timezone.now()
    DriverVehicleLink.objects.filter(driver=driver, revoked_at__isnull=True).update(
        revoked_at=now, revoke_reason=reason
    )
    driver = RideDriver.objects.select_for_update().get(pk=driver.pk)
    before = driver.status
    driver.closed_as, driver.status = before, DriverStatus.CLOSED  # who decided and why stay
    driver.save(update_fields=["closed_as", "status", "updated_at"])
    audit.record(
        actor=None,
        action=AuditAction.UPDATE,
        entity="ride.driver",
        entity_id=driver.pk,
        before={"status": before},
        after={"status": DriverStatus.CLOSED, "action": reason},
    )


# ---------------------------------------------------------------- before "go online"
def problems(driver: RideDriver, link: DriverVehicleLink | None = None) -> list[Reason]:
    """Everything that keeps this driver offline, read again now (spec §3.3 step 7). With a link,
    also what is wrong with that e-rickshaw; without one, only whether there is any."""
    driver = RideDriver.objects.select_related("licence", "account").get(pk=driver.pk)
    found = []
    if driver.status == DriverStatus.PENDING:
        found.append(_reason("RIDE_DRIVER_WAITING"))
    elif driver.status == DriverStatus.REFUSED:
        found.append(_reason("RIDE_DRIVER_REFUSED"))
    elif driver.status != DriverStatus.APPROVED:
        found.append(_reason("RIDE_DRIVER_SUSPENDED"))
    licence = licence_problem(driver.licence)
    if licence is not None:
        found.append(licence)
    if link is not None:
        found.extend(link_problems(link))
    elif not open_links(driver):
        found.append(_reason("RIDE_NO_VEHICLE"))
    return found


def link_problems(link: DriverVehicleLink) -> list[Reason]:
    """What keeps this e-rickshaw from being driven under this consent now."""
    if all(link.pk != row.pk for row in open_links(link.driver)):
        return [_reason("RIDE_LINK_ENDED")]
    registration = (
        Registration.objects.select_related("vehicle", "op_zone")
        .filter(vehicle=link.vehicle_id)
        .order_by("-created_at")
        .first()
    )
    if registration is None:
        return [_reason("RIDE_VEHICLE_NOT_ACTIVE")]
    return vehicle_problems(registration)


def _offline(driver_id: Any, vehicle_id: Any = None) -> None:
    """A suspended driver, or one who lost this e-rickshaw, takes no more trips from now on."""
    from . import live, positions

    if vehicle_id is None or live.duty(driver_id) == str(vehicle_id):
        positions.take_offline(driver_id)
