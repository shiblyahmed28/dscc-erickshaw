"""X5.4: chassis within the model licence's quota.

A manufacturer's chassis takes one place of its model's MODEL licence when it is entered, and
gives it back when the draft is deleted, its model changes or DSCC rejects it. The place is taken
under the licence's row lock (``licensing.use_quota``, which also needs the company and the model
licence valid). Records DSCC staff add themselves take nothing."""

from typing import Any

from apps.core.exceptions import BusinessRuleError
from apps.licensing import selectors
from apps.licensing import services as licensing
from apps.licensing.enums import LicenceKind, LicenceStatus
from apps.licensing.models import Licence

from .models import ApprovedModel, ChassisMaster, Manufacturer


def model_licence(maker: Manufacturer, model: ApprovedModel) -> Licence | None:
    """The newest MODEL licence of one of the maker's models, or None."""
    if maker.organisation_id is None:
        return None
    return (
        Licence.objects.filter(
            kind=LicenceKind.MODEL, organisation_id=maker.organisation_id, subject_id=model.pk
        )
        .select_related("parent")
        .order_by("-issued_at")
        .first()
    )


def usable(licence: Licence) -> bool:
    """Valid, or closed only because its quota is used up (for the refusal's wording)."""
    if selectors.is_valid(licence):
        return True
    full = licence.status == LicenceStatus.CLOSED and licence.quota_used >= (
        licence.quota_total or 0
    )
    parent = licence.parent
    return bool(full and parent is not None and selectors.is_valid(parent))


def count_without_limit(
    *, actor: Any, maker: Manufacturer, model: ApprovedModel, count: int = 1
) -> tuple[Licence | None, int]:
    """X16 (``CHASSIS_PROTECT_QUOTA`` off): nothing is refused, but the places that are left are
    still counted and shown. Returns the licence and how many of the ``count`` it took (the rest
    are entered with no place, so giving a chassis back never frees a place it did not take). A
    model without a valid licence takes none. The licence's own limit (a database constraint)
    stays: the count never passes the total."""
    licence = model_licence(maker, model)
    if licence is None or not usable(licence):
        return None, 0
    placed = min(count, max((licence.quota_total or 0) - licence.quota_used, 0))
    if placed == 0:
        return licence, 0
    try:
        return licensing.use_quota(actor=actor, licence=licence, count=placed), placed
    except BusinessRuleError:  # a licence that is not valid now counts nothing
        return None, 0


def take(*, actor: Any, maker: Manufacturer, model: ApprovedModel, count: int = 1) -> Licence:
    """Take ``count`` places of the model's quota; refuses a model without a licence, a licence
    (or company licence) that is not valid, and a quota that is too small."""
    licence = model_licence(maker, model)
    if licence is None or not usable(licence):
        raise BusinessRuleError.from_code("CHASSIS_NO_MODEL_LICENCE", model=model.model_name)
    left = (licence.quota_total or 0) - licence.quota_used
    if left < count:
        raise _full(model, left, count)
    try:
        return licensing.use_quota(actor=actor, licence=licence, count=count)
    except BusinessRuleError:
        licence.refresh_from_db()
        left = (licence.quota_total or 0) - licence.quota_used
        if left < count and usable(licence):  # another entry took the last places
            raise _full(model, left, count) from None
        raise BusinessRuleError.from_code(
            "CHASSIS_NO_MODEL_LICENCE", model=model.model_name
        ) from None


def _full(model: ApprovedModel, left: int, wanted: int) -> BusinessRuleError:
    return BusinessRuleError.from_code(
        "CHASSIS_QUOTA_FULL", model=model.model_name, left=max(left, 0), wanted=wanted
    )


def give_back(*, actor: Any, chassis: ChassisMaster) -> None:
    """Return the place this chassis took; nothing for a record that took none. The caller
    holds the chassis row's lock, so a place is given back once."""
    if chassis.quota_licence_id is None:
        return
    licensing.release_quota(actor=actor, licence=chassis.quota_licence_id)
    chassis.quota_licence_id = None
    chassis.save(update_fields=["quota_licence_id", "updated_at"])


def licence_blocked(chassis: ChassisMaster) -> bool:
    """The model licence this chassis counts against was suspended, cancelled or has expired
    (closed because the quota is used up is not a reason: the chassis is inside the quota)."""
    if chassis.quota_licence_id is None:
        return False
    return Licence.objects.filter(
        pk=chassis.quota_licence_id,
        status__in=(LicenceStatus.SUSPENDED, LicenceStatus.CANCELLED, LicenceStatus.EXPIRED),
    ).exists()
