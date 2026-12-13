"""X10.8: the public endpoints (no sign-in, no personal data), the officer endpoints' permissions,
fees read from the fee table, media, notices and the application-status check."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.core import settings_store
from apps.core.exceptions import BusinessRuleError
from apps.finance.models import FeeType
from apps.homepage import seed, selectors, services
from apps.homepage.models import HomeMedia, HomePage
from apps.person.tests.factories import fake_nid, make_person
from apps.workflow.models import Application

from .conftest import PDF, client_of, image_bytes, public

pytestmark = pytest.mark.django_db

PUB = "/api/v1/public/homepage/"
OFF = "/api/v1/homepage/"


def upload(admin, data=None, name="a.png", alt_bn="ছবি", alt_en="picture", title=""):
    return services.upload_media(
        actor=admin,
        uploaded_file=SimpleUploadedFile(name, data or image_bytes()),
        alt_bn=alt_bn,
        alt_en=alt_en,
        title=title,
    )


# ------------------------------------------------------------------------------ public
def test_nothing_published_is_a_404_and_needs_no_sign_in():
    assert client_of().get(PUB).status_code == 404


def test_the_public_payload_has_pages_menu_notices_and_both_languages(admin, s3):
    seed.seed(admin)
    en = client_of().get(PUB, {"lang": "en"}).json()
    bn = client_of().get(PUB, {"lang": "bn"}).json()
    assert en["version"] == 1 and en["lang"] == "en" and bn["lang"] == "bn"
    assert {p["slug"] for p in en["pages"]} >= {
        "home",
        "erickshaw",
        "fees",
        "faq",
        "contact",
        "guide",
    }
    assert en["menu"]["top"][0]["slug"] == "home"
    assert en["site"]["logo"]["url"].startswith("media/") and en["site"]["hero"]["alt"]
    home_en = next(p for p in en["pages"] if p["slug"] == "home")
    home_bn = next(p for p in bn["pages"] if p["slug"] == "home")
    assert home_en["blocks"][0]["heading"] == "What do you want to do?"
    assert home_bn["blocks"][0]["heading"] == "আপনি কী করতে চান?"
    cards = next(b for b in home_en["blocks"] if b["type"] == "SERVICE_CARDS")["cards"]
    assert [c["slug"] for c in cards] == ["erickshaw", "driving", "manufacturer", "garage"]
    assert len(en["notices"]) == 3
    # an unknown language falls back to Bangla
    assert client_of().get(PUB, {"lang": "xx"}).json()["lang"] == "bn"


def test_fees_are_read_from_the_fee_table_and_follow_its_changes(admin, s3):
    seed.seed(admin)

    def amount(code_row=0):
        payload = client_of().get(PUB, {"lang": "en"}).json()
        fees_page = next(p for p in payload["pages"] if p["slug"] == "erickshaw")
        table = next(b for b in fees_page["blocks"] if b["type"] == "FEE_TABLE")
        return table["items"][code_row]["fee"]["amounts"]

    assert amount(0) == ["100"]
    row = FeeType.objects.get(code="FORM", effective_to__isnull=True)
    row.amount = Decimal("250.00")
    row.save()  # a fee edit: no page is edited
    cache.clear()
    assert amount(0) == ["250"]
    assert amount(2) == ["8000", "10000"]


def test_an_unconfigured_fee_shows_no_amount_instead_of_failing(admin, s3):
    seed.seed(admin)
    FeeType.objects.filter(code="FITNESS").update(is_active=False)
    cache.clear()
    payload = client_of().get(PUB, {"lang": "en"}).json()
    page = next(p for p in payload["pages"] if p["slug"] == "erickshaw")
    steps = next(b for b in page["blocks"] if b["type"] == "STEPS")
    fitness = next(i for i in steps["items"] if i["fee"] and i["fee"]["amounts"] == [None])
    assert fitness["fee"]["amounts"] == [None]


def test_hidden_pages_and_blocks_and_closed_notices_are_not_public(admin, s3):
    p = services.create_page(actor=admin, slug="secret", title_bn="গোপন", title_en="Secret")
    services.update_page(actor=admin, page=p, is_visible=False)
    shown = services.create_page(actor=admin, slug="shown", title_bn="খোলা", title_en="Shown")
    services.add_block(actor=admin, page=shown, block_type="TEXT", data={"body_en": "<p>x</p>"})
    hidden_block = services.add_block(actor=admin, page=shown, block_type="TEXT", data={})
    services.update_block(actor=admin, block=hidden_block, is_visible=False)
    today = timezone.localdate()
    services.create_notice(actor=admin, on_date=today, title_bn="চলছে", title_en="Open")
    services.create_notice(
        actor=admin,
        on_date=today,
        title_bn="ভবিষ্যৎ",
        title_en="Future",
        publish_from=today + timedelta(days=2),
    )
    services.create_notice(
        actor=admin,
        on_date=today,
        title_bn="শেষ",
        title_en="Over",
        publish_until=today - timedelta(days=1),
    )
    services.create_notice(
        actor=admin, on_date=today, title_bn="লুকানো", title_en="Off", is_visible=False
    )
    services.publish(actor=admin)
    payload = client_of().get(PUB, {"lang": "en"}).json()
    assert [pg["slug"] for pg in payload["pages"]] == ["shown"]
    assert len(payload["pages"][0]["blocks"]) == 1
    assert [n["title"] for n in payload["notices"]] == ["Open"]


def test_the_public_payload_is_cached_and_a_publish_clears_it(admin):
    page = services.create_page(actor=admin, slug="a", title_bn="ক", title_en="A")
    services.publish(actor=admin)
    assert public("en")["pages"][0]["title"] == "A"
    services.update_page(actor=admin, page=page, title_en="B")
    assert public("en")["pages"][0]["title"] == "A"  # cached, and still the live one
    services.publish(actor=admin)
    assert public("en")["pages"][0]["title"] == "B"


def test_the_contact_block_takes_phone_address_and_hours_from_the_city_settings(admin):
    settings_store.save_current("CITY_HOTLINE", "16000", group="city")
    settings_store.save_current("CITY_OFFICE_HOURS_EN", "Mon-Fri 10-4", group="city")
    p = services.create_page(actor=admin, slug="contact-us", title_bn="যোগাযোগ", title_en="Contact")
    services.add_block(actor=admin, page=p, block_type="CONTACT", data={})
    services.publish(actor=admin)
    block = public("en")["pages"][0]["blocks"][0]
    assert block["hotline"] == "16000" and block["hours"] == "Mon-Fri 10-4" and block["address"]


# ------------------------------------------------------------------------------ officer
def test_officer_routes_need_the_permission(admin, editor, django_user_model):
    nobody = django_user_model.objects.create_user(
        "n@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    citizen = django_user_model.objects.create_user(
        "c@example.com", "pw-12345-test", user_type="CITIZEN"
    )
    for who, want in ((None, (401, 403)), (nobody, (403,)), (citizen, (403,))):
        assert client_of(who).get(OFF + "overview/").status_code in want
        assert client_of(who).post(OFF + "pages/", {"slug": "x"}, format="json").status_code in want
        assert client_of(who).post(OFF + "versions/", {}, format="json").status_code in want
    # an editor edits and previews but cannot publish or restore
    ed = client_of(editor)
    assert ed.get(OFF + "overview/").status_code == 200
    assert ed.post(OFF + "preview/").status_code == 200
    assert ed.post(OFF + "versions/", {}, format="json").status_code == 403
    assert ed.post(OFF + "restore/", {"version": 1}, format="json").status_code == 403
    assert client_of(admin).get(OFF + "versions/").status_code == 200


def test_the_whole_editing_round_trip_through_the_api(admin, s3):
    api = client_of(admin)
    made = api.post(
        OFF + "pages/",
        {
            "slug": "about",
            "title_bn": "আমাদের কথা",
            "title_en": "About",
            "colour": "blue",
            "menu": "TOP",
        },
        format="json",
    )
    assert made.status_code == 201
    pid = made.json()["id"]
    block = api.post(
        f"{OFF}pages/{pid}/blocks/",
        {"type": "TEXT", "data": {"body_en": "<p>Hi</p>"}},
        format="json",
    )
    assert block.status_code == 201
    bad_block = api.post(
        f"{OFF}pages/{pid}/blocks/",
        {"type": "FEE_TABLE", "data": {"items": [{"fee_codes": ["FORM"], "amount": "5"}]}},
        format="json",
    )
    assert bad_block.status_code == 422 and bad_block.json()["code"] == "HOMEPAGE_INVALID"
    assert api.get(OFF + "overview/").json()["has_changes"] is True
    assert api.post(OFF + "versions/", {"note": "go"}, format="json").status_code == 201
    assert api.get(OFF + "overview/").json()["has_changes"] is False
    assert (
        client_of().get(PUB, {"lang": "en"}).json()["pages"][0]["blocks"][0]["body"] == "<p>Hi</p>"
    )
    assert (
        api.post(OFF + "versions/", {}, format="json").json()["code"]
        == "HOMEPAGE_NOTHING_TO_PUBLISH"
    )
    assert (
        api.patch(f"{OFF}pages/{pid}/", {"title_en": "About us"}, format="json").status_code == 200
    )
    assert api.delete(f"{OFF}pages/{pid}/").status_code == 204
    assert api.patch(f"{OFF}pages/not-a-uuid/", {}, format="json").status_code == 404


def test_the_preview_shows_the_draft_to_whoever_holds_the_signed_link(admin, s3):
    services.create_page(actor=admin, slug="live", title_bn="চালু", title_en="Live")
    services.publish(actor=admin)
    services.create_page(actor=admin, slug="draft", title_bn="খসড়া", title_en="Draft")
    token = client_of(admin).post(OFF + "preview/").json()["token"]
    anon = client_of()
    assert [p["slug"] for p in anon.get(PUB, {"lang": "en"}).json()["pages"]] == ["live"]
    preview = anon.get(PUB, {"lang": "en", "preview": token})
    assert preview.status_code == 200 and preview.json()["preview"] is True
    assert {p["slug"] for p in preview.json()["pages"]} == {"live", "draft"}
    assert preview["Cache-Control"] == "no-store"
    assert anon.get(PUB, {"preview": token + "tampered"}).status_code == 404


# ------------------------------------------------------------------------------ media
def test_an_image_needs_alt_text_in_both_languages_and_a_pdf_needs_a_title(admin, s3):
    with pytest.raises(BusinessRuleError) as e:
        upload(admin, alt_en="")
    assert e.value.code == "HOMEPAGE_MEDIA_INVALID"
    with pytest.raises(BusinessRuleError):
        upload(admin, alt_bn="")
    with pytest.raises(BusinessRuleError):
        upload(admin, PDF, "n.pdf", alt_bn="", alt_en="")
    assert upload(admin, PDF, "n.pdf", alt_bn="", alt_en="", title="Notice").kind == "DOCUMENT"


def test_only_pictures_and_pdfs_are_taken_and_a_fake_picture_is_refused(admin, s3):
    with pytest.raises(BusinessRuleError):
        upload(admin, b"MZ\x90\x00" + b"\x00" * 300, "evil.png")
    with pytest.raises(BusinessRuleError):
        upload(admin, b"\x89PNG\r\n\x1a\n" + b"junk" * 50, "broken.png")


def test_the_size_limit_is_a_setting(admin, s3):
    settings_store.save_current("HOMEPAGE_IMAGE_MAX_MB", 1, group="system")
    big = SimpleUploadedFile("big.png", b"\x89PNG\r\n\x1a\n" + b"0" * (1024 * 1024 + 10))
    with pytest.raises(BusinessRuleError):
        services.upload_media(actor=admin, uploaded_file=big, alt_bn="ক", alt_en="a")


def test_a_picture_is_encoded_again_and_loses_its_metadata(admin, s3):
    media = upload(admin, image_bytes("JPEG", exif=True), "photo.jpg")
    stored = s3.objects[media.file.object_key]
    assert b"secret camera description" not in stored and media.file.mime_type == "image/jpeg"


def test_media_is_public_only_once_published_and_the_draft_needs_the_preview(admin, s3):
    media = upload(admin)
    url = f"{PUB}media/{media.pk}/"
    assert client_of().get(url).status_code == 404  # uploaded, in no version
    services.set_site(actor=admin, logo_id=str(media.pk), hero_id=None)
    token = client_of(admin).post(OFF + "preview/").json()["token"]
    assert client_of().get(url).status_code == 404  # in the draft only
    assert client_of().get(url, {"preview": token}).status_code == 200
    services.publish(actor=admin)
    live = client_of().get(url)
    assert live.status_code == 200 and live["Content-Type"] == "image/png"
    assert live["X-Content-Type-Options"] == "nosniff"
    assert client_of().get(url, {"preview": "bad"}).status_code == 404
    assert client_of().get(f"{PUB}media/not-a-uuid/").status_code == 404


def test_media_in_use_cannot_be_removed(admin, s3):
    media = upload(admin)
    services.set_site(actor=admin, logo_id=str(media.pk), hero_id=None)
    with pytest.raises(BusinessRuleError) as e:
        services.remove_media(actor=admin, media=media)
    assert e.value.code == "HOMEPAGE_MEDIA_IN_USE"
    services.set_site(actor=admin, logo_id=None, hero_id=None)
    services.remove_media(actor=admin, media=media)
    assert HomeMedia.objects.get(pk=media.pk).is_active is False  # switched off, never deleted


def test_a_picture_guide_step_may_use_an_uploaded_image_but_not_a_pdf(admin, s3):
    p = services.create_page(actor=admin, slug="g", title_bn="ক", title_en="g")
    pic = upload(admin)
    pdf = upload(admin, PDF, "n.pdf", alt_bn="", alt_en="", title="n")
    step = {"title_bn": "ক", "title_en": "a", "media_id": str(pic.pk)}
    services.add_block(actor=admin, page=p, block_type="PICTURE_GUIDE", data={"steps": [step]})
    with pytest.raises(BusinessRuleError):
        services.add_block(
            actor=admin,
            page=p,
            block_type="PICTURE_GUIDE",
            data={"steps": [{**step, "media_id": str(pdf.pk)}]},
        )
    services.publish(actor=admin)
    guide = public("en")["pages"][0]["blocks"][0]
    assert guide["steps"][0]["image"]["url"] == f"media/{pic.pk}/"


def test_notices_check_their_window_and_pdf(admin, s3):
    today = timezone.localdate()
    with pytest.raises(BusinessRuleError):
        services.create_notice(
            actor=admin, on_date=today, title_bn="ক", title_en="a",
            publish_from=today, publish_until=today - timedelta(days=1),
        )  # fmt: skip
    with pytest.raises(BusinessRuleError):
        services.create_notice(actor=admin, on_date=today, title_bn="", title_en="a")
    image = upload(admin)
    with pytest.raises(BusinessRuleError):
        services.create_notice(
            actor=admin, on_date=today, title_bn="ক", title_en="a", media_id=str(image.pk)
        )
    pdf = upload(admin, PDF, "n.pdf", alt_bn="", alt_en="", title="Gazette")
    notice = services.create_notice(
        actor=admin, on_date=today, title_bn="ক", title_en="a", media_id=str(pdf.pk)
    )
    services.publish(actor=admin)
    item = public("en")["notices"][0]
    assert item["file"]["url"] == f"media/{pdf.pk}/" and item["id"] == str(notice.pk)


# ------------------------------------------------------------------------------ status check
STATUS = "/api/v1/public/application-status/"


@pytest.fixture
def application(admin, django_user_model):
    person = make_person(admin, mobile="+8801712344521", nid=fake_nid(), name_en="Real Name")
    return Application.objects.create(
        application_no="ERK-X108-0001", type="NEW", channel="ONLINE", state="FITNESS_FEE_DUE",
        applicant_person=person, submitted_at=timezone.now(),
    )  # fmt: skip


def ask(no, mobile, lang="en", client=None):
    return (client or client_of()).post(
        STATUS, {"application_no": no, "mobile": mobile, "lang": lang}, format="json"
    )


def test_the_status_check_answers_only_when_number_and_mobile_both_match(application):
    for mobile in ("01712344521", "+8801712344521", "০১৭১২৩৪৪৫২১"):
        r = ask("erk-x108-0001", mobile)
        assert r.status_code == 200 and r.json()["found"] is True
    body = ask("ERK-X108-0001", "01712344521").json()
    assert set(body) == {"found", "timeline", "next"}
    assert set(body["next"]) == {"title", "text", "party"}
    text = str(body)
    for private in ("Real Name", "01712344521", "NID", "amount", "due_at", "button"):
        assert private not in text
    assert ask("ERK-X108-0001", "01712344521", lang="bn").json()["next"]["title"]


def test_every_refusal_is_the_same_neutral_answer(application):
    wrong_mobile = ask("ERK-X108-0001", "01999999999").json()
    unknown_no = ask("ERK-NOPE-9999", "01712344521").json()
    bad_input = ask("", "not a number").json()
    garbage = client_of().post(STATUS, {"application_no": "x" * 500}, format="json").json()
    assert wrong_mobile == unknown_no == bad_input == garbage == {"found": False}


def test_the_status_check_is_throttled_per_address(application):
    settings_store.save_current("HOMEPAGE_STATUS_RATE", "3/min", group="system")
    cache.clear()
    codes = [ask("ERK-X108-0001", "01999999999").status_code for _ in range(5)]
    assert codes[:3] == [200, 200, 200] and codes[3:] == [429, 429]


def test_no_personal_data_in_the_public_payload(admin, s3, application):
    seed.seed(admin)
    text = client_of().get(PUB, {"lang": "en"}).content.decode()
    assert "Real Name" not in text and "ERK-X108-0001" not in text and "01712344521" not in text


# ------------------------------------------------------------------------------ the seed
def test_the_seed_publishes_the_first_version_once_and_never_overwrites(admin, s3):
    made = seed.seed(admin)
    assert made["pages"] == 12 and made["notices"] == 3
    assert HomePage.objects.filter(kind="HOME").count() == 1
    HomePage.objects.filter(slug="faq").update(title_en="Edited by an administrator")
    assert seed.seed(admin) == {"pages": 0, "blocks": 0, "notices": 0}
    assert HomePage.objects.get(slug="faq").title_en == "Edited by an administrator"
    assert selectors.has_unpublished_changes() is True


def test_every_seeded_fee_code_resolves_against_the_seeded_fee_table(admin, s3):
    seed.seed(admin)
    payload = client_of().get(PUB, {"lang": "bn"}).json()
    missing = []
    for page in payload["pages"]:
        for block in page["blocks"]:
            for item in block.get("items", []) if block["type"] in ("STEPS", "FEE_TABLE") else []:
                fee = item.get("fee")
                if fee and None in fee["amounts"]:
                    missing.append((page["slug"], item))
    assert missing == []


def test_the_seeded_guide_and_services_are_complete(admin, s3):
    seed.seed(admin)
    payload = client_of().get(PUB, {"lang": "en"}).json()
    guide = next(p for p in payload["pages"] if p["slug"] == "guide")["blocks"][0]
    assert len(guide["steps"]) == 9 and {s["screen"] for s in guide["steps"]} >= {
        "signup",
        "pay",
        "collect",
    }
    for slug in ("erickshaw", "driving", "manufacturer", "garage"):
        page = next(p for p in payload["pages"] if p["slug"] == slug)
        assert [b["type"] for b in page["blocks"]] == ["TEXT", "STEPS", "CHECKLIST", "FEE_TABLE"]
        assert (
            page["apply_path"] == f"citizen/apply?kind={slug}"
        )  # the portal opens that application


# ---------------------------------------------------------------------- the editor's helpers
def test_the_overview_offers_the_choices_and_the_fee_codes_with_the_table_amount(admin):
    body = client_of(admin).get(OFF + "overview/").json()
    options = body["options"]
    assert "FEE_TABLE" in options["block_types"] and "green" in options["colours"]
    codes = {f["code"]: f for f in options["fee_codes"]}
    assert "FINE" not in codes  # a fine is never shown as a fee
    assert codes["FORM"]["amount"] == "100"  # read from the fee table, not typed anywhere
    assert codes["FORM"]["name_bn"] and codes["FORM"]["name_en"]


def test_the_preview_gives_a_link_to_the_public_site_with_the_token(admin):
    body = client_of(admin).post(OFF + "preview/").json()
    assert body["url"].endswith(f"/?preview={body['token']}#/")


def test_an_unused_library_picture_has_a_thumbnail_for_the_editor_only(admin, s3):
    media = upload(admin)
    url = f"{PUB}media/{media.pk}/"
    token = client_of(admin).post(OFF + "preview/").json()["token"]
    assert client_of().get(url).status_code == 404
    assert client_of().get(url, {"preview": token}).status_code == 200


def test_the_public_reads_have_their_own_larger_allowance_than_other_anonymous_calls():
    from rest_framework.settings import api_settings

    rates = api_settings.DEFAULT_THROTTLE_RATES
    n = lambda r: int(r.split("/")[0])  # noqa: E731
    assert n(rates["homepage_read"]) > n(rates["anon"])
    cache.clear()
    for _ in range(n(rates["anon"]) + 5):  # more than the ordinary anonymous allowance
        assert client_of().get(PUB, {"lang": "bn"}).status_code in (200, 404)
