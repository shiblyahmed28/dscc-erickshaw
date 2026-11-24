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
    def test_only_999_nids_are_accepted(self):
        with self.assertRaises(ValidationError):
            make("1234567890")
        assert not NidRecord.objects.exists()
        with override_settings(ALLOW_ANY_NID=True):
            make("1234567890")
        assert NidRecord.objects.count() == 1

    def test_digit_counts(self):
        for bad in ("999", "99900000000000000000"):
            with self.assertRaises(ValidationError):
                make(bad)
        for good in ("9990000001", "9990000000001", "99900000000000001"):
            make(good)

    def test_the_import_refuses_the_whole_file_on_one_real_looking_nid(self):
        from openpyxl import Workbook

        wb = Workbook()
        ws = wb.active
        ws.append(list(importing.COLUMNS))
        for nid in ("9990000000011", "1990000000012"):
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
        with self.assertRaises(importing.ImportProblem) as ctx:
            importing.import_records("x.xlsx", buf.getvalue())
        assert "999" in ctx.exception.problems[0]
        assert not NidRecord.objects.exists()  # nothing was imported

    def test_the_import_creates_and_updates(self):
        csv = "nid,name_bn,name_en,date_of_birth,gender\n9990000000021,আলম,Alam,1990-01-01,MALE\n"
        assert importing.import_records("a.csv", csv.encode()) == 1
        csv2 = (
            "nid,name_bn,name_en,date_of_birth\n9990000000021,আলম,Alam Two,1990-01-02\n"
        )
        importing.import_records("a.csv", csv2.encode())
        row = NidRecord.objects.get(nid="9990000000021")
        assert row.name_en == "Alam Two" and row.date_of_birth == date(1990, 1, 2)
        with self.assertRaises(importing.ImportProblem):
            importing.import_records("a.xlsx", b"not a workbook")
        bad_date = "nid,name_bn,date_of_birth\n9990000000022,ক,tomorrow\n"
        with self.assertRaises(importing.ImportProblem):
            importing.import_records("a.csv", bad_date.encode())


class Seed(TestCase):
    def test_seed_makes_200_synthetic_records_and_can_repeat(self):
        out = StringIO()
        call_command("seed_records", stdout=out)
        call_command("seed_records", stdout=out)
        assert NidRecord.objects.count() == 200
        assert all(r.nid.startswith("999") for r in NidRecord.objects.all())
        assert NidRecord.objects.filter(status="BLOCKED").count() == 4
        assert NidRecord.objects.filter(nid="9990000000001").exists()


class Routing(TestCase):
    def test_the_admin_login_and_the_api_answer_under_the_nidmock_prefix(self):
        login = self.client.get("/nidmock/login/")
        assert (
            login.status_code == 200
            and b"/nidmock/static/admin/css/base.css" in login.content
        )
        assert self.client.get("/nidmock/").status_code == 302  # to /nidmock/login/
        out = self.client.post(
            "/nidmock/api/v1/verify/", "{}", content_type="application/json"
        )
        assert out.status_code == 401  # the same view, reached through the prefix
