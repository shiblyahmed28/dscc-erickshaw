"""The ride settings that need more than a type: the SOS numbers, area codes and distances."""

import pytest

from apps.core import settings_store
from apps.core.exceptions import BusinessRuleError
from apps.core.settings_services import change_setting

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    ("key", "good", "bad"),
    [
        ("RIDE_CONTROL_ROOM_MOBILES", ["01712345678", "+8801812345678"], ["12345"]),
        ("RIDE_SERVICE_AREAS", ["DSCC"], ["DSC"]),
        ("RIDE_SERVICE_AREAS", [], ["DSCC", "NOWHERE"]),
        ("RIDE_SEARCH_RADIUS_M", 3000, 3001),
        ("RIDE_SEARCH_MAX_RADIUS_M", 1000, 999),
    ],
)
def test_a_wrong_value_is_refused(staff, area, key, good, bad):
    actor = staff().user
    with pytest.raises(BusinessRuleError) as refused:
        change_setting(actor=actor, key=key, value=bad)
    assert refused.value.code == "SETTING_INVALID"
    change_setting(actor=actor, key=key, value=good)
    assert settings_store.get_value(key) == good
