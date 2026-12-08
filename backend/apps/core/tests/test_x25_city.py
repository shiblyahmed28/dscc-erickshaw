"""X2.5: the city's identity is a setting. Changing it changes the numbers, the headings of every
document, the e-mail frame, the SMS and status texts, the SMS sender, the plate prefix and what the
portals fetch; the defaults are today's DSCC values."""

from pathlib import Path

import pytest
from django.conf import settings as django_settings
from django.template.loader import render_to_string
from rest_framework.test import APIClient

from apps.core import city, numbering, pdf, storage
from apps.core import settings_services as svc
from apps.core.exceptions import BusinessRuleError
from apps.core.messages import message_pair
from apps.core.models import File
from apps.iam.tests.conftest import make_actor, rbac  # noqa: F401  (fixtures)

pytestmark = pytest.mark.django_db

CCC = {
    "CITY_CODE": "CCC",
    "CITY_NAME_BN": "চট্টগ্রাম সিটি কর্পোরেশন",
    "CITY_NAME_EN": "Chattogram City Corporation",
    "CITY_SHORT_BN": "সিসিসি",
    "PLATE_CITY_BN": "চট্টগ্রাম",
    "PLATE_CITY_EN": "Chattogram",
    "CITY_ADDRESS_BN": "ওয়াসা ভবন, চট্টগ্রাম",
    "CITY_ADDRESS_EN": "WASA Bhaban, Chattogram",
    "CITY_WEBSITE": "www.ccc.example",
}
OLD_NAMES = ("Dhaka South", "ঢাকা দক্ষিণ", "ডিএসসিসি", "DSCC")
PNG = (  # a 1x1 PNG
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f"
    b"\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\xf8\xff\xff?\x00\x05\xfe\x02\xfe\xa7\x9a\xa0\xa0\x00"
    b"\x00\x00\x00IEND\xaeB`\x82"
)


@pytest.fixture
def admin(make_actor):  # noqa: F811
    return make_actor("dscc_admin")


def switch_to_ccc(admin) -> None:
    for key, value in CCC.items():
        svc.change_setting(actor=admin, key=key, value=value)


# ------------------------------------------------------------------ the defaults


def test_the_defaults_are_the_values_the_system_always_printed():
    c = city.get_city()
    assert (c.code, c.short_bn, c.short_en) == ("DSCC", "ডিএসসিসি", "DSCC")
    assert c.name_bn == "ঢাকা দক্ষিণ সিটি কর্পোরেশন" and c.name_en == "Dhaka South City Corporation"
    assert (c.plate_bn, c.plate_en) == ("ঢাকা দক্ষিণ", "Dhaka South")
    assert c.website == "www.dscc.gov.bd" and c.address_bn == "নগর ভবন, ঢাকা-১০০০"
    assert (float(c.map_lat), float(c.map_lng), c.map_zoom) == (23.72, 90.41, 12)
    assert numbering.registration_no(2026) == "DSCC-ER-2026-000001"
    assert numbering.driver_no(2026) == "DSCC-DRV-2026-000001"


# ------------------------------------------------------------------ numbers


def test_changing_the_code_changes_the_prefix_of_new_numbers_only(admin):
    before = numbering.registration_no(2026)
    switch_to_ccc(admin)
    after = numbering.registration_no(2026)
    assert before == "DSCC-ER-2026-000001" and after == "CCC-ER-2026-000002"  # same series
    assert numbering.driver_no(2026) == "CCC-DRV-2026-000001"
    assert city.registration_prefix() == "CCC-ER"
    # the other numbers do not carry the city
    assert numbering.invoice_no(2026).startswith("INV-")


def test_the_plate_prefix_comes_from_the_city_unless_a_format_was_saved(admin):
    from apps.fleet import numbering_format

    assert numbering_format.get_format().city_prefix_bn == "ঢাকা দক্ষিণ"
    switch_to_ccc(admin)
    fmt = numbering_format.get_format()
    assert (fmt.city_prefix_bn, fmt.city_prefix_en) == ("চট্টগ্রাম", "Chattogram")
    saved = numbering_format.save_format(
        actor=admin, data={"city_prefix_bn": "বন্দর", "city_prefix_en": "Port"}
    )
    assert saved.city_prefix_bn == "বন্দর"
    assert numbering_format.get_format().city_prefix_en == "Port"  # the saved format wins


# ------------------------------------------------------------------ documents


def test_every_pdf_template_takes_its_heading_from_the_city_settings(admin):
    switch_to_ccc(admin)
    context = {"city": city.pdf_context()}
    templates = sorted(Path(django_settings.BASE_DIR, "templates", "pdf").glob("*.html"))
    assert len(templates) >= 14
    headed = 0
    for path in templates:
        html = render_to_string(f"pdf/{path.name}", context)
        assert not [w for w in OLD_NAMES if w in html], path.name
        headed += "চট্টগ্রাম সিটি কর্পোরেশন" in html
    assert headed >= 10  # the documents that print the corporation's name print the new one


def test_the_e_mail_frame_and_the_status_words_follow_the_city(admin):
    switch_to_ccc(admin)
    html = render_to_string("email/base.html", {"city": city.text_context(), "subject": "x"})
    assert "Chattogram City Corporation" in html and "সিসিসি" in html and "CCC e-rickshaw" in html
    assert not [w for w in OLD_NAMES if w in html]
    from apps.workflow import transitions

    assert "সিসিসি" in transitions.label("UNDER_DSCC_VERIFICATION")["bn"]
    assert transitions.label("UNDER_DSCC_VERIFICATION")["en"] == "Under CCC verification"
    assert "CCC desk" in transitions.next_action("READY_FOR_COLLECTION")["en"]


def test_the_pdf_engine_gives_every_template_the_city_and_the_caller_may_override(
    admin, monkeypatch
):
    seen: list[dict] = []

    def fake_render(template, context):
        seen.append(context)
        return "<p>x</p>"

    monkeypatch.setattr(pdf, "render_to_string", fake_render)
    monkeypatch.setattr(pdf, "HTML", lambda **kw: type("H", (), {"write_pdf": lambda s: b"%PDF"})())
    switch_to_ccc(admin)
    pdf.render_bytes("pdf/receipt.html", {})
    assert seen[-1]["city"]["code"] == "CCC" and seen[-1]["city"]["logo"].startswith("data:image/")
    pdf.render_bytes("pdf/receipt.html", {"city": {"code": "OWN"}})
    assert seen[-1]["city"] == {"code": "OWN"}


def test_the_blue_book_cover_and_the_card_use_the_setting(admin):
    switch_to_ccc(admin)
    cover = render_to_string("pdf/blue_book.html", {"city": city.pdf_context(), "v": {"zone": {}}})
    assert "চট্টগ্রাম সিটি কর্পোরেশন" in cover and "ঢাকা" not in cover
    assert "ফি-মুক্ত" not in cover  # the registration fee is paid (ADR-X88)
    card = render_to_string("pdf/card.html", {"city": city.pdf_context(), "d": {}})
    assert "ওয়াসা ভবন, চট্টগ্রাম" in card and "www.ccc.example" in card


# ------------------------------------------------------------------ messages


def test_the_sms_texts_and_the_sender_follow_the_city(admin):
    from apps.core import settings_store
    from apps.iam import otp
    from apps.iam.enums import OtpPurpose
    from integrations.sms import sender_name

    assert sender_name() == "DSCC"  # SMS_SENDER_NAME is empty: the city code
    switch_to_ccc(admin)
    assert sender_name() == "CCC"
    settings_store.save_current("SMS_SENDER_NAME", "CCCBD", group="system")
    assert sender_name() == "CCCBD"  # the provider-approved name wins when it is set
    bn, en = otp._TEXT[OtpPurpose.SIGNUP]
    names = otp._names()
    assert en.format(code="123456", minutes=5, **names).startswith("CCC e-rickshaw")
    assert bn.format(code="১২৩", minutes=5, **names).startswith("চট্টগ্রাম সিটি কর্পোরেশন ই-রিকশা")
    handover = otp._TEXT[OtpPurpose.HANDOVER][0].format(code="১", minutes=5, **names)
    assert "সিসিসি ডেস্কের" in handover


def test_business_error_messages_that_name_the_city_use_its_current_words(admin):
    from apps.core.messages import MESSAGES

    codes = [c for c, (bn, en) in MESSAGES.items() if "{city_" in bn or "{city_" in en]
    assert len(codes) >= 8
    switch_to_ccc(admin)
    for code in codes:
        bn, en = message_pair(code)
        assert not [w for w in OLD_NAMES if w in bn or w in en], code
        assert "{" not in bn and "{" not in en, code


# ----------------------------------------------------------- the public endpoint and the logo


def test_the_portals_fetch_the_city_without_signing_in(admin):
    anonymous = APIClient()
    body = anonymous.get("/api/v1/core/city/").json()
    assert body["code"] == "DSCC" and body["name_bn"] == "ঢাকা দক্ষিণ সিটি কর্পোরেশন"
    assert body["logo_url"] is None and body["map"] == {"lat": 23.72, "lng": 90.41, "zoom": 12}
    assert set(body) == {
        "code", "name_bn", "name_en", "short_bn", "short_en", "address_bn", "address_en",
        "website", "hotline", "logo_url", "map",
    }  # fmt: skip
    switch_to_ccc(admin)
    svc.change_setting(actor=admin, key="MAP_CENTER_LAT", value="22.35")
    svc.change_setting(actor=admin, key="MAP_DEFAULT_ZOOM", value=11)
    again = anonymous.get("/api/v1/core/city/").json()
    assert again["code"] == "CCC" and again["map"]["lat"] == 22.35 and again["map"]["zoom"] == 11
    logo = anonymous.get("/api/v1/core/city/logo/")
    assert logo.status_code == 200 and logo["Content-Type"] == "image/png"  # the bundled logo


def _logo_file(mime: str = "image/png", size: int | None = None) -> File:
    size = len(PNG) if size is None else size
    return File.objects.create(
        bucket="b", object_key=f"core/2026/12/logo-{mime[-3:]}.png", original_name="logo.png",
        mime_type=mime, size_bytes=size, sha256="0" * 64, purpose="OTHER",
    )  # fmt: skip


def test_an_uploaded_logo_is_served_and_printed_and_only_an_image_is_accepted(admin, monkeypatch):
    monkeypatch.setattr(storage, "read_object", lambda key, *, max_bytes: PNG)
    file = _logo_file()
    svc.change_setting(actor=admin, key="CITY_LOGO", value=str(file.pk))
    body = APIClient().get("/api/v1/core/city/").json()
    assert body["logo_url"] == f"/api/v1/core/city/logo/?v={file.pk}"
    served = APIClient().get(body["logo_url"])
    assert served.content == PNG and served["Cache-Control"].startswith("public")
    assert city.pdf_context()["logo"].startswith("data:image/png;base64,iVBOR")
    # not an image, too big, not a file at all: refused
    for bad in (
        str(_logo_file("application/pdf").pk),
        str(_logo_file("image/webp", city.LOGO_MAX_BYTES + 1).pk),
        "not-a-uuid",
        "00000000-0000-0000-0000-000000000000",
    ):
        with pytest.raises(BusinessRuleError) as e:
            svc.change_setting(actor=admin, key="CITY_LOGO", value=bad)
        assert e.value.code == "CITY_LOGO_INVALID"
    svc.change_setting(actor=admin, key="CITY_LOGO", value="")  # back to the bundled logo
    assert APIClient().get("/api/v1/core/city/").json()["logo_url"] is None


def test_a_persons_document_cannot_be_named_as_the_public_logo(admin):
    """X2 audit: the logo is served without signing in, so a PERSON_DOC image must be refused."""
    doc = _logo_file()
    doc.purpose = "PERSON_DOC"
    doc.save(update_fields=["purpose"])
    with pytest.raises(BusinessRuleError) as e:
        svc.change_setting(actor=admin, key="CITY_LOGO", value=str(doc.pk))
    assert e.value.code == "CITY_LOGO_INVALID"


def test_an_unreadable_logo_falls_back_to_the_bundled_one(admin, monkeypatch):
    def broken(key, *, max_bytes):
        raise OSError("gone")

    monkeypatch.setattr(storage, "read_object", broken)
    svc.change_setting(actor=admin, key="CITY_LOGO", value=str(_logo_file().pk))
    assert city.logo_bytes()[0] == city.BUNDLED_LOGO.read_bytes()  # a document still prints


# ------------------------------------------------------------------ who may change it, and what


def test_only_the_dscc_admin_changes_the_city_and_bad_values_are_refused(make_actor):  # noqa: F811
    dscc, police, clerk = make_actor("dscc_admin"), make_actor("police_admin"), make_actor("cro")
    url = "/api/v1/core/settings/CITY_NAME_EN/versions/"

    def put(user, value):
        c = APIClient()
        c.force_authenticate(user)
        return c.post(url, {"value": value, "reason": "x"}, format="json")

    assert put(dscc, "Chattogram City Corporation").status_code == 201
    assert put(police, "Hacked").status_code in (403, 404)
    assert put(clerk, "Hacked").status_code in (403, 404)
    assert city.get_city().name_en == "Chattogram City Corporation"
    for key, bad in (
        ("CITY_CODE", "dscc!"), ("CITY_CODE", "D"), ("CITY_CODE", "TOOLONGCODE1"),
        ("CITY_CODE", ""), ("CITY_NAME_BN", "  "), ("CITY_WEBSITE", "not a url"),
        ("MAP_CENTER_LAT", "95"), ("MAP_CENTER_LNG", "-181"), ("MAP_CENTER_LAT", "NaN"),
        ("MAP_DEFAULT_ZOOM", 25), ("MAP_DEFAULT_ZOOM", 1),
    ):  # fmt: skip
        with pytest.raises(BusinessRuleError) as e:
            svc.change_setting(actor=dscc, key=key, value=bad)
        assert e.value.code == "SETTING_INVALID", (key, bad)


def test_loading_the_apps_reads_nothing_from_the_database():
    """The city's words are read when something is rendered, never when a module is imported (a
    sample built at import time once did): Django would warn that the database was used while the
    apps were still loading."""
    import subprocess
    import sys

    code = (
        "import os, django; "
        "os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.test'); "
        "django.setup()"
    )
    done = subprocess.run(  # noqa: S603 - our own interpreter and a fixed program
        [sys.executable, "-W", "error::RuntimeWarning", "-c", code],
        cwd=django_settings.BASE_DIR,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert done.returncode == 0, done.stderr[-600:]
