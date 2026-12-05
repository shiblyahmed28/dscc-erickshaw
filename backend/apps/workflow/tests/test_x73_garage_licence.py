"""X7.3: the registration form picks only **licensed** garages (REVISION_X §8.6).

The picker in the map is not the only door: a citizen (or an officer) can type a ``garage_id``.
The step must refuse it, and the refusal for an online citizen stays **neutral** (rule 19 — the
real reason must not tell them anything about another record).
"""

# ruff: noqa: F811
import pytest

from apps.geo.enums import GarageStatus
from apps.geo.models import Garage
from apps.workflow import steps
from apps.workflow.tests import factories as f
from apps.workflow.tests.test_engine import masters, person, submitted, world  # noqa: F401

pytestmark = pytest.mark.django_db


def _unlicensed(world) -> Garage:
    """An APPROVED garage that holds no licence."""
    from apps.fleet.tests.factories import make_garage

    garage = make_garage(world.ward, status=GarageStatus.APPROVED, licensed=False)
    return garage


def _picks(world, garage) -> dict:
    """The form's data when the garage is picked by hand."""
    return f.zone_garage(world.zone, garage={"mode": "existing", "garage_id": str(garage.pk)})


def test_the_form_refuses_an_unlicensed_garage(world):
    """The typed id cannot slip past the picker."""
    garage = _unlicensed(world)

    result = steps.validate_zone_garage(world.draft(), _picks(world, garage))

    codes = {e["code"] for e in result.errors if e["field"].startswith("garage")}
    assert "GARAGE_LICENCE_INACTIVE" in codes, result.errors


def test_the_form_accepts_a_licensed_garage(world):
    """The licensed garage is still picked — X7.3 tightens the rule, it does not break it."""
    garage = world.garage

    result = steps.validate_zone_garage(world.draft(), _picks(world, garage))

    codes = {e["code"] for e in result.errors if e["field"].startswith("garage")}
    assert codes == set(), result.errors
    assert result.data["garage"]["garage_id"] == str(garage.pk)


def test_the_form_refuses_a_suspended_garage(world):
    """The licence decides: a suspended licence stops the pick, even though the garage row
    still says APPROVED."""
    from apps.licensing.models import Licence

    garage = world.garage
    licence = Licence.objects.filter(
        subject_type__app_label="geo", subject_type__model="garage", subject_id=garage.pk
    ).first()
    assert licence is not None
    licence.status = "SUSPENDED"
    licence.save(update_fields=["status", "updated_at"])

    result = steps.validate_zone_garage(world.draft(), _picks(world, garage))

    codes = {e["code"] for e in result.errors if e["field"].startswith("garage")}
    assert "GARAGE_LICENCE_INACTIVE" in codes, result.errors


def test_a_citizen_gives_neutral_refusal_for_an_unlicensed_garage(world):
    """Rule 19: whether a garage holds a licence is not the citizen's to learn."""
    garage = _unlicensed(world)
    app = world.draft()
    app.channel = "ONLINE"

    result = steps.validate_zone_garage(app, _picks(world, garage))

    codes = {e["code"] for e in result.errors if e["field"].startswith("garage")}
    assert codes == {steps.NEUTRAL_REFUSAL}, result.errors


def test_the_picker_offers_only_licensed_garages(world):
    """The garage options the officer's screen shows are the licensed ones."""
    from apps.geo import selectors

    licensed = world.garage
    unlicensed = _unlicensed(world)

    ids = [str(g.pk) for g in selectors.pickable_garages()]

    assert str(licensed.pk) in ids
    assert str(unlicensed.pk) not in ids
