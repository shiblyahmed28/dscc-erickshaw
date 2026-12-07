import json
from datetime import date
from io import BytesIO, StringIO

from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase, override_settings

from . import importing, matching
from .models import NidRecord

URL = "/api/v1/verify/"
KEY = {"HTTP_X_API_KEY": "dev-key"}
BANGLA = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
BN_NID = "9990000000001".translate(BANGLA)


def make(nid="9990000000001", **over):
    values = {
        "name_bn": "রহিম উদ্দিন",
        "name_en": "Rahim Uddin",
        "father_name_bn": "করিম উদ্দিন",
        "father_name_en": "Karim Uddin",
        "mother_name_bn": "রহিমা বেগম",
        "mother_name_en": "Rahima Begum",
        "date_of_birth": date(1985, 3, 12),
    }
    values.update(over)
    return NidRecord.objects.create(nid=nid, **values)


class MatchingRules(TestCase):
    def test_names_ignore_case_punctuation_honorifics_and_spaces(self):
        for given in ("RAHIM UDDIN", "  rahim   uddin ", "Md. Rahim Uddin", "Mohammad Rahim-Uddin",
                      "Mst Rahim Uddin", "Muhammad Rahim Uddin"):  # fmt: skip
            assert matching.names_match(given, "Rahim Uddin"), given
        for given in ("মোঃ রহিম উদ্দিন", "মোছাঃ রহিম উদ্দিন", "মোহাম্মদ রহিম উদ্দিন"):
            assert matching.names_match(given, "রহিম উদ্দিন"), given
        assert not matching.names_match("Rahim Uddin Khan", "Rahim Uddin")
        assert not matching.names_match("", "Rahim Uddin")

    def test_nid_digits_are_normalised(self):
        assert matching.normalise_nid(BN_NID) == "9990000000001"
        assert matching.normalise_nid(" 999-000-0000001 ") == "9990000000001"

    def test_results(self):
        record = make()
        ok = matching.verify(
            record,
            {"name_en": "md rahim uddin", "name_bn": "রহিম উদ্দিন", "father_name": "Karim Uddin",
             "mother_name": "রহিমা বেগম", "date_of_birth": "1985-03-12"},
        )  # fmt: skip
        assert (
            ok["result"] == "VERIFIED"
            and len(ok["matched"]) == 5
            and ok["mismatched"] == []
        )
        partial = matching.verify(
            record, {"name_en": "Rahim Uddin", "date_of_birth": "1985-03-13"}
        )
        assert partial["result"] == "PARTIAL" and partial["matched"] == ["name_en"]
        assert partial["mismatched"] == [
            {
                "field": "date_of_birth",
                "submitted": "1985-03-13",
                "on_record": "1985-03-12",
            }
        ]
        assert matching.verify(None, {})["result"] == "NOT_FOUND"
        record.status = "BLOCKED"
        assert (
            matching.verify(record, {"name_en": "Rahim Uddin"})["result"] == "BLOCKED"
        )
        # nothing sent besides the NID: nothing to contradict
        assert matching.verify(make("9990000000002"), {})["result"] == "VERIFIED"


class VerifyApi(TestCase):
    def setUp(self):
        cache.clear()
        make()

    def post(self, body, **headers):
        return self.client.post(
            URL, json.dumps(body), content_type="application/json", **headers
        )

    def test_an_api_key_is_required(self):
        assert self.post({"nid": "9990000000001"}).status_code == 401
        assert (
            self.post({"nid": "9990000000001"}, HTTP_X_API_KEY="wrong").status_code
            == 401
        )
        assert self.client.get(URL, **KEY).status_code == 405

    def test_outcomes(self):
        ok = self.post({"nid": BN_NID, "name_en": "Rahim Uddin"}, **KEY).json()
        assert ok["result"] == "VERIFIED" and ok["checked_at"]
        bad = self.post(
            {"nid": "9990000000001", "name_en": "Someone Else"}, **KEY
        ).json()
        assert (
            bad["result"] == "PARTIAL"
            and bad["mismatched"][0]["on_record"] == "Rahim Uddin"
        )
        assert (
            self.post({"nid": "9990000000099"}, **KEY).json()["result"] == "NOT_FOUND"
        )

    def test_bad_requests(self):
        assert self.post({}, **KEY).status_code == 400
        assert (
            self.client.post(
                URL, "x", content_type="application/json", **KEY
            ).status_code
            == 400
        )
        assert self.post([1], **KEY).status_code == 400

    @override_settings(RATE_LIMIT_PER_MINUTE=3)
    def test_rate_limit(self):
        codes = [
            self.post({"nid": "9990000000001"}, **KEY).status_code for _ in range(5)
        ]
        assert codes == [200, 200, 200, 429, 429]


class SyntheticDataRule(TestCase):
    def test_any_nid_is_accepted(self):
        make("0171234567")
        make("01987654321098765")
        make("9990000000001")
        assert NidRecord.objects.count() == 3

    def test_digit_counts(self):
        for bad in ("999", "99900000000000000000"):
            with self.assertRaises(ValidationError):
                make(bad)
        for good in ("0171234567", "9990000000001", "01987654321098765"):
            make(good)

    def test_the_import_refuses_the_whole_file_on_one_bad_nid(self):
        from openpyxl import Workbook

        wb = Workbook()
        ws = wb.active
        ws.append(list(importing.COLUMNS))
        for nid in ("999", "99900000000000000000"):
            ws.append(
                [
                    nid,
                    "নাম",
                    "Name",
                    "",
                    "",
                    "",
                    "",
                    "1990-01-01",
                    "MALE",
                    "",
                    "",
                    "ACTIVE",
                ]
            )
        buf = BytesIO()
        wb.save(buf)
        with self.assertRaises(importing.ImportProblem):
            importing.import_records("x.xlsx", buf.getvalue())
        assert not NidRecord.objects.exists()  # nothing was imported

    def test_the_import_creates_and_updates(self):
        csv = "nid,name_bn,name_en,date_of_birth,gender\n0171234567,আলম,Alam,1990-01-01,MALE\n"
        assert importing.import_records("a.csv", csv.encode()) == 1
        csv2 = (
            "nid,name_bn,name_en,date_of_birth\n0171234567,আলম,Alam Two,1990-01-02\n"
        )
        importing.import_records("a.csv", csv2.encode())
        row = NidRecord.objects.get(nid="0171234567")
        assert row.name_en == "Alam Two" and row.date_of_birth == date(1990, 1, 2)
        with self.assertRaises(importing.ImportProblem):
            importing.import_records("a.xlsx", b"not a workbook")
        bad_date = "nid,name_bn,date_of_birth\n0171234568,ক,tomorrow\n"
        with self.assertRaises(importing.ImportProblem):
            importing.import_records("a.csv", bad_date.encode())


class Seed(TestCase):
    def test_seed_makes_about_300_invented_records_and_can_repeat(self):
        out = StringIO()
        call_command("seed_records", stdout=out)
        first = {r.nid: r.name_en for r in NidRecord.objects.all()}
        call_command("seed_records", stdout=out)
        assert NidRecord.objects.count() == 300
        assert {r.nid: r.name_en for r in NidRecord.objects.all()} == first  # deterministic
        demo = NidRecord.objects.filter(nid__startswith="999")
        assert demo.count() == 200 and demo.filter(status="BLOCKED").count() == 4
        one = NidRecord.objects.get(nid="9990000000001")  # the R3.3 identity is kept
        assert (one.name_en, one.date_of_birth) == ("Karim Mia", date(1960, 4, 7))
        lengths = {len(r.nid) for r in NidRecord.objects.exclude(nid__startswith="999")}
        assert lengths == {10, 13, 17}
        for r in NidRecord.objects.all():
            assert r.name_bn and r.name_en and r.father_name_bn and r.mother_name_en
            assert "ওয়ার্ড" in r.present_address and "ঢাকা-" in r.present_address
            assert r.permanent_address.startswith("গ্রাম:")


class Portal(TestCase):
    def setUp(self):
        from django.contrib.auth.models import User

        call_command("seed_records", stdout=StringIO())
        self.staff = User.objects.create_user("clerk", password="pw-x26-test", is_staff=True)

    def test_the_portal_needs_the_admin_login(self):
        r = self.client.get("/")
        assert r.status_code == 302 and r["Location"].startswith("/login/")
        assert self.client.get("/record/1/").status_code == 302
        from django.contrib.auth.models import User

        plain = User.objects.create_user("plain", password="pw-x26-test")
        self.client.force_login(plain)  # not staff
        assert self.client.get("/").status_code == 302

    def test_search_by_nid_bangla_digits_part_of_a_nid_and_name(self):
        self.client.force_login(self.staff)
        home = self.client.get("/")
        assert home.status_code == 200 and "সাম্প্রতিক রেকর্ড".encode() in home.content
        assert "৩০০".encode() in home.content  # the total, in Bangla digits
        rec = NidRecord.objects.get(nid="9990000000001")
        r = self.client.post("/", {"q": "9990000000001"})
        assert r.status_code == 200 and rec.name_bn.encode() in r.content
        r = self.client.post("/", {"q": BN_NID})
        assert rec.name_bn.encode() in r.content
        r = self.client.post("/", {"q": "999000000000"})  # part of a NID
        assert "(৯)".encode() in r.content  # 9990000000001 … 9990000000009
        first = rec.name_en.split()[0]
        r = self.client.post("/", {"q": first})
        assert rec.name_en.encode() in r.content
        r = self.client.post("/", {"q": "zzzz-no-such-name"})
        assert "কোনো রেকর্ড পাওয়া যায়নি".encode() in r.content
        r = self.client.post("/", {"q": "12"})  # too few digits: nothing
        assert "কোনো রেকর্ড পাওয়া যায়নি".encode() in r.content

    def test_the_record_view_in_bangla_and_english(self):
        self.client.force_login(self.staff)
        rec = NidRecord.objects.get(nid="9990000000002")
        r = self.client.get(f"/record/{rec.pk}/")
        assert r.status_code == 200
        for value in (rec.name_bn, rec.father_name_bn, rec.present_address, "ছবি নেই"):
            assert value.encode() in r.content
        assert "৯৯৯০০০০০০০০০২".encode() in r.content
        en = self.client.get(f"/record/{rec.pk}/?lang=en")
        assert rec.name_en.encode() in en.content and b"No photo" in en.content
        assert b"9990000000002" in en.content
        assert self.client.get("/record/999999/").status_code == 404

    def test_a_nid_search_never_puts_the_nid_in_a_url(self):
        self.client.force_login(self.staff)
        r = self.client.get("/")
        assert b'method="post"' in r.content and b'name="q"' in r.content

    def test_the_dashboard_counts_the_records_and_the_hub(self):
        call_command("seed_hub", stdout=StringIO())
        self.client.force_login(self.staff)
        r = self.client.get("/?lang=en")
        for text in ('data-stat="total"', ">300<", ">294<", ">6<", 'data-stat="cities"', ">3<"):
            assert text.encode() in r.content, text
        assert "মক / Mock — ডেমো ব্যবহারের জন্য".encode() in r.content

    @override_settings(NATIONAL_NID_PEPPER="history-pepper")
    def test_the_record_shows_what_the_hub_holds_for_that_nid(self):
        call_command("seed_hub", stdout=StringIO())
        self.client.force_login(self.staff)
        rec = NidRecord.objects.get(nid="9990000000001")
        r = self.client.get(f"/record/{rec.pk}/?lang=en")
        assert b"Dhaka North City Corporation" in r.content and b"E-rickshaw" in r.content
        other = NidRecord.objects.get(nid="9990000000199")
        r = self.client.get(f"/record/{other.pk}/?lang=en")
        assert b"The hub has nothing for this NID." in r.content

    @override_settings(NATIONAL_NID_PEPPER="")
    def test_without_the_pepper_there_is_no_history(self):
        self.client.force_login(self.staff)
        rec = NidRecord.objects.get(nid="9990000000001")
        r = self.client.get(f"/record/{rec.pk}/?lang=en")
        assert b"The hub has nothing for this NID." in r.content


class Login(TestCase):
    def setUp(self):
        from django.contrib.auth.models import User

        User.objects.create_user("clerk", password="pw-x102-test", is_staff=True)
        User.objects.create_user("plain", password="pw-x102-test")

    def sign_in(self, name, password="pw-x102-test", **extra):
        return self.client.post("/login/", {"username": name, "password": password, **extra})

    def test_the_sign_in_page_is_marked_as_a_mock_and_loads_its_own_files(self):
        r = self.client.get("/login/")
        assert r.status_code == 200
        assert "মক / Mock — ডেমো ব্যবহারের জন্য".encode() in r.content
        assert b"/static/records/portal.css" in r.content
        assert b"http://" not in r.content and b"https://" not in r.content  # no CDN

    def test_only_a_staff_account_with_its_password_gets_in(self):
        for name, password in (("plain", "pw-x102-test"), ("clerk", "wrong")):
            r = self.sign_in(name, password)
            assert r.status_code == 200 and b'role="alert"' in r.content, name
        r = self.sign_in("clerk")
        assert r.status_code == 302 and r["Location"] == "/"
        assert self.client.get("/").status_code == 200
        r = self.client.post("/logout/")
        assert r.status_code == 302 and r["Location"] == "/login/"
        assert self.client.get("/").status_code == 302

    def test_next_never_leaves_the_portal(self):
        r = self.sign_in("clerk", next="https://elsewhere.example/")
        assert r["Location"] == "/"

    def test_the_cookies_have_their_own_names(self):
        self.sign_in("clerk")
        assert "nidmock_sessionid" in self.client.cookies
        assert "sessionid" not in self.client.cookies


class Routing(TestCase):
    def test_the_portal_the_admin_and_the_api_answer_at_the_root(self):
        login = self.client.get("/admin/login/")
        assert login.status_code == 200 and b"/static/admin/css/base.css" in login.content
        assert b"/static/records/admin.css" in login.content
        assert self.client.get("/").status_code == 302  # to /login/
        assert self.client.get("/admin/").status_code == 302
        out = self.client.post("/api/v1/verify/", "{}", content_type="application/json")
        assert out.status_code == 401
        assert self.client.get("/nidmock/").status_code == 404  # nginx redirects the old path

    @override_settings(RATE_LIMIT_PER_MINUTE=1)
    def test_a_forwarded_for_header_does_not_reset_the_rate_limit(self):
        cache.clear()
        codes = [
            self.client.post(
                "/api/v1/verify/", '{"nid": "9990000000001"}', content_type="application/json",
                HTTP_X_FORWARDED_FOR=address, **KEY,
            ).status_code
            for address in ("10.0.0.1", "10.0.0.2")
        ]  # fmt: skip
        assert codes == [200, 429]
