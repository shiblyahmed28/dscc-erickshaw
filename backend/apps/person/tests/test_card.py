import io
from datetime import UTC, date, datetime, timedelta

import pytest
from django.db import IntegrityError, transaction
from pypdf import PdfReader
from rest_framework.test import APIClient

from apps.core import pdf, storage
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog, File
from apps.person import services
from apps.person.enums import CardStatus
from apps.person.models import DriverCard
from apps.person.tests.factories import make_person

pytestmark = pytest.mark.django_db
MM = 72 / 25.4


@pytest.fixture(autouse=True)
def object_store(monkeypatch):
    """An in-memory object store (no MinIO needed)."""
    objects: dict[str, bytes] = {}
    monkeypatch.setattr(
        storage, "put_object", lambda key, data, content_type: objects.__setitem__(key, data)
    )
    monkeypatch.setattr(storage, "read_object", lambda key, *, max_bytes: objects[key][:max_bytes])
    monkeypatch.setattr(storage, "delete_object", lambda key: objects.pop(key, None))
    monkeypatch.setattr(
        storage,
        "presign_get",
        lambda key, name, **kw: (
            f"https://files.test/{key}",
            datetime(2030, 1, 1, tzinfo=UTC),
        ),
    )
    return objects


@pytest.fixture
def actor(django_user_model):
    return django_user_model.objects.create_user(
        "card@dscc.local", "pw-12345-test", user_type="STAFF"
    )


@pytest.fixture
def driver(actor):
    return make_person(
        actor,
        as_driver=True,
        name_bn="আব্দুল করিম",
        name_en="ABDUL KARIM",
        date_of_birth=date(1985, 6, 15),
    )


def text_of(file: File, store) -> str:
    return "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(store[file.object_key])).pages)


def test_the_pdf_engine_renders_bangla_conjuncts_with_the_embedded_font():
    data = pdf.render_bytes(
        "pdf/driver_card.html",
        {
            "name_bn": "শ্রীমতী ক্ষমা চক্রবর্তী",
            "name_en": "KHOMA",
            "card_no": "DSCC-DRV-2026-000001",
            "issued_on_bn": "২১ নভেম্বর ২০২৬",
            "issued_on_en": "21 November 2026",
            "version": 1,
        },
    )
    reader = PdfReader(io.BytesIO(data))
    assert data.startswith(b"%PDF-") and len(reader.pages) == 1
    box = reader.pages[0].mediabox
    assert (round(float(box.width) / MM, 1), round(float(box.height) / MM, 1)) == (
        85.6,
        54.0,
    )  # CR80
    text = reader.pages[0].extract_text()
    # Bangla conjuncts come back reordered from text extraction, so only ASCII is compared; the
    # Bangla glyphs are proven by the embedded font below (and by the card screenshot in verify)
    assert "DSCC-DRV-2026-000001" in text and "KHOMA" not in text  # the Bangla name only (ADR-X89)
    fonts = {
        f.get("/BaseFont", "")
        for r in reader.pages[0]["/Resources"]["/Font"].values()
        for f in [r.get_object()]
    }
    assert any("Noto-Sans-Bengali" in str(f) for f in fonts)  # embedded from backend/static/fonts


def test_store_generated_keeps_the_hash_and_the_audit_row(actor, object_store):
    f = pdf.render(
        "pdf/driver_card.html",
        {"name_bn": "ক", "card_no": "X", "version": 1},
        actor=actor,
        name="a.pdf",
        app="person",
    )
    assert (
        f.purpose == "GENERATED_PDF"
        and f.mime_type == "application/pdf"
        and f.object_key in object_store
    )
    assert f.size_bytes == len(object_store[f.object_key]) and len(f.sha256) == 64
    assert AuditLog.objects.filter(entity="core.file", entity_id=str(f.pk)).exists()
    from apps.core import files

    with pytest.raises(BusinessRuleError):
        files.store_generated(actor=actor, data=b"", name="x.pdf")


def test_issue_card_creates_a_bangla_pdf_and_mirrors_the_profile(
    actor, driver, object_store, pdf_html
):
    card = services.issue_driver_card(actor=actor, person=driver)
    profile = driver.driver_profile
    profile.refresh_from_db()
    assert (
        card.card_no == profile.driver_no and card.version == 1 and card.status == CardStatus.ACTIVE
    )
    assert (profile.card_no, profile.card_status) == (
        card.card_no,
        "ACTIVE",
    ) and profile.card_issued_on == card.issued_on
    text = text_of(card.file, object_store)
    page = pdf_html("driver_card")
    assert profile.driver_no in text and driver.name_bn in page and "চালক পরিচয়পত্র" in page
    assert "ABDUL KARIM" not in page and "Driver ID card" not in page
    assert card.file.purpose == "GENERATED_PDF" and "person/" in card.file.object_key
    row = AuditLog.objects.get(action=AuditAction.ISSUE)
    assert row.entity == "person.driver_card" and row.after["version"] == 1 and row.before is None


def test_a_reissue_needs_a_reason_and_keeps_the_old_card_as_history(actor, driver):
    first = services.issue_driver_card(actor=actor, person=driver)
    with pytest.raises(BusinessRuleError) as e:
        services.issue_driver_card(actor=actor, person=driver)
    assert e.value.code == "REASON_REQUIRED"
    second = services.issue_driver_card(actor=actor, person=driver, reason="Card was lost")
    first.refresh_from_db()
    assert (first.status, first.status_reason) == (CardStatus.LOST, "Card was lost")
    assert (
        second.version == 2
        and second.status == CardStatus.ACTIVE
        and second.card_no == first.card_no
    )
    third = services.issue_driver_card(
        actor=actor, person=driver, reason="Damaged badly", previous_status=CardStatus.REVOKED
    )
    second.refresh_from_db()
    assert second.status == CardStatus.REVOKED and third.version == 3
    assert list(
        DriverCard.objects.filter(driver_profile=driver.driver_profile).values_list(
            "version", "status"
        )
    ) == [(3, "ACTIVE"), (2, "REVOKED"), (1, "LOST")]
    row = AuditLog.objects.filter(action=AuditAction.ISSUE).latest("at")
    assert row.before["version"] == 2 and row.after["replaced"] == {
        "status": "REVOKED",
        "reason": "Damaged badly",
    }
    with pytest.raises(BusinessRuleError) as e:
        services.issue_driver_card(actor=actor, person=driver, reason="x", previous_status="ACTIVE")
    assert e.value.code == "CARD_STATUS_INVALID"


def test_the_database_allows_only_one_active_card_per_driver(actor, driver):
    card = services.issue_driver_card(actor=actor, person=driver)
    with pytest.raises(IntegrityError), transaction.atomic():
        DriverCard.objects.create(
            driver_profile=driver.driver_profile,
            card_no="X",
            version=9,
            issued_on=date.today(),
            status="ACTIVE",
        )
    DriverCard.objects.create(
        driver_profile=driver.driver_profile,
        card_no="X",
        version=9,
        issued_on=date.today(),
        status="LOST",
    )
    assert card.pk


def test_card_needs_a_driver_profile_and_an_eligible_age(actor):
    plain = make_person(actor)
    with pytest.raises(BusinessRuleError) as e:
        services.issue_driver_card(actor=actor, person=plain)
    assert e.value.code == "DRIVER_PROFILE_REQUIRED"
    from apps.person.models import DriverProfile

    kid = make_person(actor, date_of_birth=date.today() - timedelta(days=365 * 12))
    DriverProfile.objects.create(person=kid, driver_no="DSCC-DRV-T-000001")
    with pytest.raises(BusinessRuleError) as e:
        services.issue_driver_card(actor=actor, person=kid)
    assert e.value.code == "PERSON_TOO_YOUNG_DRIVER"
    assert (
        not DriverCard.objects.exists()
        and not File.objects.filter(purpose="GENERATED_PDF").exists()
    )


def test_a_photo_document_is_printed_on_the_card(actor, driver, object_store):
    # X17: the picture must decode (the earlier hand-made PNG had a broken data stream, which only
    # printing tolerated), so the fixture is a real, small image
    import io as _io

    from PIL import Image

    from apps.person.models import PersonDocument

    buffer = _io.BytesIO()
    Image.new("RGB", (200, 250), (120, 80, 60)).save(buffer, "PNG")
    png = buffer.getvalue()
    f = File.objects.create(
        bucket="b",
        object_key="person/photo.png",
        original_name="p.png",
        mime_type="image/png",
        size_bytes=len(png),
        sha256="0" * 64,
        purpose="PERSON_DOC",
    )
    object_store[f.object_key] = png
    PersonDocument.objects.create(person=driver, doc_type="PHOTO", file=f)
    # X17 (ADR-X117): the card embeds the picture cropped to its box, as a JPEG
    assert services._photo_data_uri(driver).startswith("data:image/jpeg;base64,")
    card = services.issue_driver_card(actor=actor, person=driver)
    assert (
        PdfReader(io.BytesIO(object_store[card.file.object_key])).pages[0].images
    )  # the photo is in the PDF
    # X17 (its prompt, 3.6 and 5): a photo that exists but cannot be fetched stops the document; it
    # used to be made with an empty photo box (ADR-X122)
    object_store.pop("person/photo.png")
    with pytest.raises(BusinessRuleError) as e:
        services._photo_data_uri(driver)
    assert e.value.code == "CARD_PHOTO_UNREADABLE"


def api(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def test_card_api_permissions_and_responses(actor, driver, django_user_model, grant):
    def staff(*codes):
        u = django_user_model.objects.create_user(
            f"s{len(codes)}{django_user_model.objects.count()}@dscc.local",
            "pw-12345-test",
            user_type="STAFF",
        )
        if codes:
            grant(u, *codes)
        return u

    issuer, reader, none = (
        staff("driver.issue_card", "page.drivers"),
        staff("page.drivers"),
        staff(),
    )
    url = f"/api/v1/person/drivers/{driver.pk}/"
    assert api(reader).post(url + "issue-card/", {}, format="json").status_code == 403
    assert api(none).get(url + "card-pdf/").status_code == 403
    assert (
        api(reader).get(url + "card-pdf/").status_code == 404
        and api(reader).get(url + "card-pdf/").json()["code"] == "CARD_NOT_FOUND"
    )
    r = api(issuer).post(url + "issue-card/", {}, format="json")
    assert (
        r.status_code == 201
        and r.json()["version"] == 1
        and r.json()["card_no"].startswith("DSCC-DRV-")
        and "file" not in r.json()
    )
    link = api(reader).get(url + "card-pdf/").json()
    assert (
        link["url"].startswith("https://files.test/person/")
        and link["status"] == "ACTIVE"
        and link["version"] == 1
    )
    again = api(issuer).post(url + "issue-card/", {}, format="json")
    assert again.status_code == 422 and again.json()["code"] == "REASON_REQUIRED"
    ok = api(issuer).post(
        url + "issue-card/",
        {"reason": "Lost on the road", "previous_status": "LOST"},
        format="json",
    )
    assert ok.status_code == 201 and ok.json()["version"] == 2
    old = api(reader).get(url + "card-pdf/", {"version": 1}).json()
    assert old["status"] == "LOST" and api(reader).get(url + "card-pdf/").json()["version"] == 2
    assert (
        api(issuer)
        .post(url + "issue-card/", {"reason": "x", "previous_status": "ACTIVE"}, format="json")
        .status_code
        == 400
    )
