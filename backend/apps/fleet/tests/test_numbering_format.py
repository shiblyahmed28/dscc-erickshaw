# ruff: noqa: RUF001
"""R5.1: the registration number format, the global serial, the settings API and search."""

import pytest
from rest_framework.test import APIClient

from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog
from apps.fleet import numbering_format as nf

pytestmark = pytest.mark.django_db
F = "/api/v1/fleet/number-format/"


def fmt(**over) -> nf.NumberFormat:
    return nf.validate(over)


def number(f, *, ward=7, serial=1, zone=1):
    return nf.format_number(
        f, letter_bn="ক", letter_en="ka", zone_number=zone, ward_number=ward, serial=serial
    )


def test_the_default_example_of_the_prompt():
    assert number(fmt()) == ("ঢাকা দক্ষিণ-ক-০৭-০০০০১", "Dhaka South-KA-07-00001")


def test_every_zone_mode_and_separator():
    assert number(fmt(zone_part_mode="ZONE_NUMBER"), zone=3) == (
        "ঢাকা দক্ষিণ-৩-০৭-০০০০১", "Dhaka South-3-07-00001"
    )  # fmt: skip
    assert number(fmt(zone_part_mode="FIXED"))[1] == "Dhaka South-E-07-00001"
    assert number(fmt(zone_part_mode="FIXED", zone_fixed_bn="ই"))[0] == "ঢাকা দক্ষিণ-ই-০৭-০০০০১"
    assert number(fmt(zone_part_mode="NONE")) == ("ঢাকা দক্ষিণ-০৭-০০০০১", "Dhaka South-07-00001")
    assert number(fmt(use_city_prefix=False)) == ("ক-০৭-০০০০১", "KA-07-00001")
    assert number(fmt(use_city_prefix=False, zone_part_mode="NONE")) == ("০৭-০০০০১", "07-00001")
    assert number(fmt(separator="/"))[1] == "Dhaka South/KA/07/00001"
    assert number(fmt(separator=" "))[1] == "Dhaka South KA 07 00001"
    assert number(fmt(separator=""))[1] == "Dhaka SouthKA0700001"
    assert number(fmt(serial_digits=6), serial=12)[1].endswith("-07-000012")
    assert number(fmt(), ward=0)[1].endswith("-00-00001")  # no ward known


def test_invalid_settings_are_refused():
    for bad in (
        {"zone_part_mode": "X"},
        {"separator": "#"},
        {"serial_digits": 2},
        {"use_city_prefix": True, "city_prefix_en": " "},
        {"zone_part_mode": "FIXED", "zone_fixed_bn": ""},
    ):
        with pytest.raises(BusinessRuleError) as e:
            nf.validate(bad)
        assert e.value.code == "NUMBER_FORMAT_INVALID"


def test_the_serial_is_global_and_stops_at_the_limit():
    from django.db import transaction

    f = fmt(serial_digits=3)
    with transaction.atomic():
        assert [nf.next_serial(f) for _ in range(3)] == [1, 2, 3]
    with transaction.atomic():
        for _ in range(996):
            nf.next_serial(f)  # up to 999
        with pytest.raises(BusinessRuleError) as e:
            nf.next_serial(f)
        assert e.value.code == "REG_SERIAL_EXHAUSTED"


def test_search_tokens_ignore_script_case_and_separator():
    en, bn = nf.search_tokens("ক-০৭ / 00001")
    assert en == ["ক", "07", "00001"] and bn == ["ক", "০৭", "০০০০১"]
    assert nf.search_tokens("ga 07")[0] == ["GA", "07"]
    assert nf.looks_like_number("GA-07-00001") and nf.looks_like_number("০৭ ০০০০১")
    # the whole number as printed on the plate, vowel signs included
    assert nf.looks_like_number("ঢাকা দক্ষিণ-গ-০১-০০০০১")
    assert not nf.looks_like_number("ঢাকা দক্ষিণ") and not nf.looks_like_number("GA-0001*")
    assert not nf.looks_like_number("DSCCER") and not nf.looks_like_number("12345")


def staff(django_user_model, grant, *codes):
    user = django_user_model.objects.create_user(
        f"nf{django_user_model.objects.count()}@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(user, *codes)
    c = APIClient()
    c.force_authenticate(user)
    return c


def test_settings_api_preview_permissions_and_audit(django_user_model, grant):
    viewer = staff(django_user_model, grant, "page.settings")
    manager = staff(django_user_model, grant, "page.settings", "settings.number_format_manage")
    nobody = staff(django_user_model, grant, "page.dashboard")
    assert nobody.get(F).status_code == 403
    got = viewer.get(F).json()
    assert got["separator"] == "-" and got["serial_limit"] == 99999
    assert got["label_bn"] == "ই-রিকশা নিবন্ধন নম্বর"
    assert viewer.put(F, {"separator": "/"}, format="json").status_code == 403
    prev = viewer.post(
        F + "preview/", {"use_city_prefix": False, "ward": 7, "serial": 1}, format="json"
    )
    assert prev.status_code == 200 and prev.json()["en"] == "KA-07-00001"
    assert prev.json()["bn"] == "ক-০৭-০০০০১" and prev.json()["today_bn"].endswith("বঙ্গাব্দ")
    assert nf.get_format().separator == "-"  # a preview saves nothing
    done = manager.put(
        F, {"separator": "/", "serial_digits": 6, "label_bn": "নিবন্ধন নং"}, format="json"
    )
    assert done.status_code == 200 and done.json()["serial_limit"] == 999999
    assert nf.get_format().separator == "/" and nf.get_label_bn() == "নিবন্ধন নং"
    bad = manager.put(F, {"zone_part_mode": "ZONE_NUMBER", "separator": "#"}, format="json")
    assert bad.status_code == 400
    row = AuditLog.objects.filter(entity="fleet.number_format").latest("at")
    assert row.before["separator"] == "-" and row.after["separator"] == "/"


def test_admin_and_super_admin_may_change_it():
    from apps.iam.registry import DEFAULT_ROLES

    holders = {r.code for r in DEFAULT_ROLES if "settings.number_format_manage" in r.permissions}
    assert holders == {"super_admin", "dscc_admin"}


def test_a_format_that_cannot_be_stored_or_would_break_issued_serials_is_refused():
    from django.db import transaction

    with pytest.raises(BusinessRuleError) as e:  # longer than the 40-character column
        nf.validate({"city_prefix_bn": "ক" * 40, "city_prefix_en": "K" * 40})
    assert e.value.code == "NUMBER_FORMAT_INVALID" and "length" in e.value.message_en
    with transaction.atomic():
        for _ in range(1500):
            nf.next_serial(nf.NumberFormat())
    with pytest.raises(BusinessRuleError) as e:  # 3 digits end at 999, 1,500 are already used
        nf.validate({"serial_digits": 3})
    assert "serial_digits" in e.value.message_en
    assert nf.validate({"serial_digits": 4}).serial_digits == 4


def test_a_rolled_back_issuance_gives_the_serial_back():
    from django.db import transaction

    f = nf.NumberFormat()
    with pytest.raises(RuntimeError), transaction.atomic():
        assert nf.next_serial(f) == 1
        raise RuntimeError("issuance failed after the number was taken")
    with transaction.atomic():
        assert nf.next_serial(f) == 1  # nothing was skipped


@pytest.mark.django_db(transaction=True)
def test_parallel_issuances_get_consecutive_serials_without_gaps():
    import threading

    from django.db import connection, transaction

    taken: list[int] = []
    errors: list[str] = []

    def go():
        try:
            with transaction.atomic():
                taken.append(nf.next_serial(nf.NumberFormat()))
        except Exception as exc:
            errors.append(repr(exc))
        finally:
            connection.close()

    threads = [threading.Thread(target=go) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == [] and sorted(taken) == list(range(1, 11))
