"""X2.6: the mock national hub. Each city reports with its own key; only hashes and counts are
accepted and served."""

import hashlib
import hmac
import json
from io import StringIO

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings

from .models import City, Count, key_digest

H1 = "a" * 64
H2 = "b" * 64


def post(client, path, body, key):
    return client.post(
        f"/api/v1/hub/{path}/",
        json.dumps(body),
        content_type="application/json",
        HTTP_X_API_KEY=key,
    )


class HubApi(TestCase):
    def setUp(self):
        cache.clear()
        for code, key in (("DSCC", "k-dscc"), ("DNCC", "k-dncc"), ("CCC", "k-ccc")):
            city = City(code=code, name_bn=code, name_en=code)
            city.set_key(key)
            city.save()

    def report(self, key, city, nid_hash=H1, kind="ERICKSHAW", count=1):
        body = {"city": city, "nid_hash": nid_hash, "kind": kind, "count": count}
        return post(self.client, "report", body, key)

    def test_a_city_reports_and_another_city_sees_the_totals(self):
        assert self.report("k-dncc", "DNCC", count=2).status_code == 200
        assert self.report("k-ccc", "CCC", kind="DRIVING").status_code == 200
        assert self.report("k-dncc", "DNCC", count=3).status_code == 200  # replaces, not adds
        r = post(self.client, "totals", {"nid_hash": H1}, "k-dscc")
        assert r.status_code == 200
        assert r.json() == {
            "city": "DSCC",
            "totals": {"ERICKSHAW": {"DNCC": 3}, "DRIVING": {"CCC": 1}},
        }
        assert post(self.client, "totals", {"nid_hash": H2}, "k-dscc").json()["totals"] == {}

    def test_a_count_of_zero_is_kept_but_not_served(self):
        self.report("k-dncc", "DNCC", count=2)
        self.report("k-dncc", "DNCC", count=0)
        assert Count.objects.get().count == 0
        assert post(self.client, "totals", {"nid_hash": H1}, "k-ccc").json()["totals"] == {}

    def test_every_call_needs_a_valid_key_of_an_active_city(self):
        assert self.report("", "DSCC").status_code == 401
        assert self.report("wrong", "DSCC").status_code == 401
        City.objects.filter(code="DSCC").update(is_active=False)
        assert self.report("k-dscc", "DSCC").status_code == 401
        assert post(self.client, "totals", {"nid_hash": H1}, "nope").status_code == 401

    def test_a_key_reports_only_for_its_own_city(self):
        assert self.report("k-dncc", "DSCC").status_code == 403
        assert not Count.objects.exists()

    def test_names_and_nids_are_refused_only_hashes_and_counts_are_accepted(self):
        base = {"city": "DSCC", "nid_hash": H1, "kind": "ERICKSHAW", "count": 1}
        for extra in ({"name_en": "Rahim"}, {"nid": "1987654320013"}, {"date_of_birth": "1985"}):
            r = post(self.client, "report", {**base, **extra}, "k-dscc")
            assert r.status_code == 400, extra
        for bad in ({"nid_hash": "1987654320013"}, {"nid_hash": "A" * 64}, {"kind": "BOAT"},
                    {"count": -1}, {"count": "2"}, {"count": True}):  # fmt: skip
            assert post(self.client, "report", {**base, **bad}, "k-dscc").status_code == 400, bad
        r = post(self.client, "totals", {"nid_hash": H1, "name_en": "x"}, "k-dscc")
        assert r.status_code == 400
        assert post(self.client, "totals", {"nid_hash": "123"}, "k-dscc").status_code == 400
        assert not Count.objects.exists()

    def test_the_key_is_stored_only_as_a_hash(self):
        city = City.objects.get(code="DSCC")
        assert city.api_key_hash == key_digest("k-dscc") and "k-dscc" not in city.api_key_hash
        assert city.key_matches("k-dscc") and not city.key_matches("k-dncc")

    def test_the_hub_also_answers_under_the_nidmock_prefix(self):
        r = self.client.post(
            "/nidmock/api/v1/hub/totals/",
            json.dumps({"nid_hash": H1}),
            content_type="application/json",
            HTTP_X_API_KEY="k-dscc",
        )
        assert r.status_code == 200

    @override_settings(HUB_RATE_LIMIT_PER_MINUTE=2)
    def test_the_hub_has_its_own_rate_limit_per_city(self):
        assert self.report("k-dncc", "DNCC").status_code == 200
        assert self.report("k-dncc", "DNCC").status_code == 200
        assert self.report("k-dncc", "DNCC").status_code == 429
        assert self.report("k-ccc", "CCC").status_code == 200  # another city, its own budget

    def test_only_post(self):
        assert self.client.get("/api/v1/hub/totals/").status_code == 405


class HubAdmin(TestCase):
    def test_the_counts_page_shows_totals_per_city(self):
        from django.contrib.auth.models import User

        admin = User.objects.create_superuser("a", "a@example.com", "pw-x26-test")
        self.client.force_login(admin)
        call_command("seed_hub", stdout=StringIO())
        r = self.client.get("/nidmock/admin/hub/count/")
        assert r.status_code == 200 and b"Totals per city" in r.content
        assert b"DNCC" in r.content and b"Dhaka North City Corporation" in r.content
        assert self.client.get("/nidmock/admin/hub/city/").status_code == 200


@override_settings(
    HUB_CITY_KEYS="DSCC:s-dscc,DNCC:s-dncc,CCC:s-ccc", NATIONAL_NID_PEPPER="seed-pepper"
)
class SeedHub(TestCase):
    def test_seed_makes_three_cities_with_keys_and_demo_counts_and_can_repeat(self):
        call_command("seed_hub", stdout=StringIO())
        call_command("seed_hub", stdout=StringIO())
        assert list(City.objects.values_list("code", flat=True)) == ["CCC", "DNCC", "DSCC"]
        assert City.objects.get(code="DNCC").key_matches("s-dncc")
        digest = hmac.new(b"seed-pepper", b"9990000000001", hashlib.sha256).hexdigest()
        rows = Count.objects.filter(nid_hash=digest)
        assert {(r.city.code, r.kind, r.count) for r in rows} == {
            ("DNCC", "ERICKSHAW", 2),
            ("CCC", "ERICKSHAW", 1),
        }
        assert not Count.objects.filter(nid_hash__contains="999").exists()

    @override_settings(NATIONAL_NID_PEPPER="")
    def test_without_the_pepper_only_the_cities(self):
        call_command("seed_hub", stdout=StringIO())
        assert City.objects.count() == 3 and not Count.objects.exists()
