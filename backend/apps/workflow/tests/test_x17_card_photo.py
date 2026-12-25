# ruff: noqa: F811
"""X17: the owner's photo is on the printed card (bug fix) and every photo document reads safely."""

import base64
import io
import os

import pytest
from PIL import Image
from pypdf import PdfReader
from rest_framework.test import APIClient

from apps.core import photos, storage
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog, File
from apps.finance.models import Invoice
from apps.fleet import selectors as fleet_selectors
from apps.fleet.models import DocumentPrint
from apps.iam.enums import ScopeType
from apps.workflow import card_print, selectors
from apps.workflow.models import Application, ApplicationDocument
from apps.workflow.tests.test_engine import (  # noqa: F401
    masters,
    person,
    world,
)
from apps.workflow.tests.test_issuance import (  # noqa: F401
    approved,
    object_store,
)
from apps.workflow.tests.test_plate_print import issued, signatory_set  # noqa: F401

pytestmark = pytest.mark.django_db
R = "/api/v1/fleet/registrations/"


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


def jpeg(image: Image.Image, **kw) -> bytes:
    out = io.BytesIO()
    image.save(out, "JPEG", **kw)
    return out.getvalue()


def phone_photo(*, exif_orientation: int | None = 6) -> bytes:
    """A 4.3 megapixel phone picture, over 3 MB: **landscape**, top-left red, bottom-right blue,
    with the EXIF orientation 6 a phone writes when it is held upright (so it must be turned)."""
    flat = Image.new("RGB", (2400, 1800), (200, 30, 30))
    flat.paste((30, 30, 200), (1200, 0, 2400, 1800))
    noise = Image.frombytes("RGB", (2400, 1800), os.urandom(2400 * 1800 * 3))
    image = Image.blend(flat, noise, 0.4)
    exif = Image.Exif()
    if exif_orientation:
        exif[0x0112] = exif_orientation
    return jpeg(image, quality=95, exif=exif)


def owner_of(reg):
    return fleet_selectors.current_owner(reg.vehicle).person


def put_photos(reg, object_store, data: bytes, mime="image/jpeg") -> None:
    for d in ApplicationDocument.objects.filter(
        application_id=reg.application_id, doc_type="PHOTO", file__isnull=False
    ):
        object_store[d.file.object_key] = data
        d.file.mime_type = mime
        d.file.size_bytes = len(data)
        d.file.save(update_fields=["mime_type", "size_bytes"])


def card_images(object_store, row) -> list[Image.Image]:
    reader = PdfReader(io.BytesIO(object_store[row.file.object_key]))
    return [i.image for i in reader.pages[0].images]


def photo_box_image(object_store, row) -> Image.Image:
    """The photo of the card's front: the one image that is neither the logo nor the QR."""
    images = [i for i in card_images(object_store, row) if i.size not in ((447, 447),)]
    photos_ = [i for i in images if 0.7 < i.width / i.height < 0.9]
    assert photos_, [i.size for i in images]
    return photos_[0].convert("RGB")


@pytest.fixture
def real_read(monkeypatch, object_store):
    """The object store with the real read semantics (``max_bytes + 1`` bytes at most)."""
    monkeypatch.setattr(
        storage, "read_object", lambda key, *, max_bytes: object_store[key][: max_bytes + 1]
    )


# --- the reproduction: a real phone photo, rotated by EXIF, over 3 MB ---


def test_a_phone_photo_over_3_mb_is_printed_whole_and_upright_on_the_card(
    issued, world, signatory_set, object_store, real_read
):
    reg, actor = issued, world.actor
    data = phone_photo()
    assert len(data) > 3_000_000  # the old reader cut everything after 3 MB
    put_photos(reg, object_store, data)
    row = card_print.print_card(actor=actor, registration=reg)
    image = photo_box_image(object_store, row)
    assert abs(image.width / image.height - 24 / 30) < 0.01  # cropped to the printed box
    assert (
        len(
            {
                image.getpixel((x, y))
                for x in range(0, image.width, 40)
                for y in range(0, image.height, 40)
            }
        )
        > 5
    )  # not one colour
    top, bottom = (
        image.getpixel((image.width // 2, 30)),
        image.getpixel((image.width // 2, image.height - 30)),
    )
    # turned upright by its EXIF orientation: the red half is at the top, the blue at the bottom,
    # and the bottom is real picture (a cut-off read would print it as flat grey)
    assert top[0] > top[2] + 60 and bottom[2] > bottom[0] + 60


def test_the_card_never_embeds_bytes_that_do_not_decode(
    issued, world, signatory_set, object_store, real_read
):
    reg, actor = issued, world.actor
    put_photos(reg, object_store, phone_photo()[:3_000_001])  # what the old read produced
    with pytest.raises(BusinessRuleError) as e:
        card_print.print_card(actor=actor, registration=reg)
    assert e.value.code == "CARD_PHOTO_UNREADABLE" and not DocumentPrint.objects.exists()
    assert "পড়া যাচ্ছে না" in e.value.message_bn
    put_photos(reg, object_store, b"not an image at all", mime="image/png")
    with pytest.raises(BusinessRuleError) as e:
        card_print.print_card(actor=actor, registration=reg)
    assert e.value.code == "CARD_PHOTO_UNREADABLE"


def test_a_photo_larger_than_the_read_limit_is_an_error(
    issued, world, signatory_set, object_store, real_read, monkeypatch
):
    put_photos(issued, object_store, phone_photo())
    monkeypatch.setattr(photos, "MAX_READ_BYTES", 1_000_000)
    with pytest.raises(BusinessRuleError) as e:
        card_print.print_card(actor=world.actor, registration=issued)
    assert e.value.code == "CARD_PHOTO_UNREADABLE"


# --- which photo is chosen ---


def make_file(object_store, data: bytes, mime="image/jpeg", key=None) -> File:
    key = key or f"x17/{len(object_store)}.jpg"
    object_store[key] = data
    return File.objects.create(
        bucket="b",
        object_key=key,
        original_name="p.jpg",
        mime_type=mime,
        size_bytes=len(data),
        sha256="0" * 64,
        purpose="APPLICATION_DOC",
    )


def small_jpeg(colour) -> bytes:
    return jpeg(Image.new("RGB", (300, 400), colour))


@pytest.mark.parametrize(
    "state", ["UNDER_DSCC_VERIFICATION", "APPROVED", "READY_FOR_COLLECTION", "COLLECTED"]
)
def test_the_registration_applications_photo_is_used_whatever_its_state(issued, state):
    Application.objects.filter(pk=issued.application_id).update(state=state)
    found = selectors.card_photo(issued, owner_of(issued))
    assert found is not None and found[1] == "REGISTRATION_APPLICATION"


def test_of_two_photos_the_verified_then_the_newest_wins_and_rejected_never(issued, object_store):
    docs = list(
        ApplicationDocument.objects.filter(
            application_id=issued.application_id, doc_type="PHOTO", file__isnull=False
        ).order_by("created_at")
    )
    assert len(docs) == 2
    older, newer = docs
    ApplicationDocument.objects.filter(pk__in=[older.pk, newer.pk]).update(status="PENDING")
    assert selectors.card_photo(issued, owner_of(issued))[0] == str(newer.file_id)
    ApplicationDocument.objects.filter(pk=older.pk).update(status="VERIFIED")
    assert selectors.card_photo(issued, owner_of(issued))[0] == str(older.file_id)
    ApplicationDocument.objects.filter(pk=older.pk).update(status="REJECTED")
    ApplicationDocument.objects.filter(pk=newer.pk).update(status="REJECTED")
    assert selectors.card_photo(issued, owner_of(issued)) is None


def test_the_nid_copy_and_other_documents_are_never_taken_for_the_photo(issued, object_store):
    ApplicationDocument.objects.filter(
        application_id=issued.application_id, doc_type="PHOTO"
    ).delete()
    nid = ApplicationDocument.objects.filter(
        application_id=issued.application_id, doc_type="NID_COPY"
    ).first()
    assert nid is not None and nid.file_id  # the NID copy is there, and is not a photo
    assert selectors.card_photo(issued, owner_of(issued)) is None


def test_after_a_transfer_the_old_owners_photo_is_not_printed_for_the_new_owner(
    issued, object_store
):
    from apps.person.models import Person

    other = Person.objects.exclude(pk=owner_of(issued).pk).first() or owner_of(issued)
    if other.pk == owner_of(issued).pk:  # a second person for the test
        from apps.core import pii

        other = Person.objects.create(
            name_bn="করিম", name_en="KARIM", gender="MALE", date_of_birth="1980-01-01",
            nid_hash=pii.nid_hash("1980123456"), nid_last4="3456",
            nid_encrypted=pii.encrypt("1980123456"),
        )  # fmt: skip
    assert selectors.card_photo(issued, other) is None  # not the applicant, no photo of their own


def test_a_verified_person_photo_is_the_last_resort(issued, object_store):
    from apps.person.models import PersonDocument

    ApplicationDocument.objects.filter(
        application_id=issued.application_id, doc_type="PHOTO"
    ).update(file=None)
    owner = owner_of(issued)
    file = make_file(object_store, small_jpeg((10, 200, 10)))
    PersonDocument.objects.create(person=owner, doc_type="PHOTO", file=file, status="PENDING")
    assert selectors.card_photo(issued, owner) is None  # a pending one is not trusted
    PersonDocument.objects.update(status="VERIFIED")
    assert selectors.card_photo(issued, owner) == (str(file.pk), "PERSON_DOCUMENT")


def test_no_photo_blocks_the_print_and_the_officer_may_upload_one(
    issued, world, person, signatory_set, object_store
):
    reg = issued
    ApplicationDocument.objects.filter(application_id=reg.application_id, doc_type="PHOTO").update(
        file=None
    )
    assert card_print.status(reg)["has_photo"] is False
    with pytest.raises(BusinessRuleError) as e:
        card_print.print_card(actor=world.actor, registration=reg)
    assert e.value.code == "CARD_NO_PHOTO"

    officer = person("officer")
    upload = make_file(object_store, phone_photo(exif_orientation=None))
    upload.purpose = "PERSON_DOC"
    upload.uploaded_by = officer
    upload.save(update_fields=["purpose", "uploaded_by"])
    out = api(officer).post(
        f"{R}{reg.pk}/card-owner-photo/", {"file_id": str(upload.pk)}, format="json"
    )
    assert out.status_code == 201, out.content
    assert card_print.status(reg)["has_photo"] is True
    upload.refresh_from_db()
    assert upload.size_bytes < 1_000_000  # normalised like any photo (it was over 3 MB)
    assert AuditLog.objects.filter(
        entity="fleet.registration",
        entity_id=str(reg.pk),
        after__has_key="card_owner_photo_uploaded",
    ).exists()
    row = card_print.print_card(actor=world.actor, registration=reg)
    assert photo_box_image(object_store, row).width > 50


# --- normalised when attached ---


def test_the_wizards_documents_step_normalises_a_photo_in_place(issued, object_store):
    from apps.workflow import steps

    data = phone_photo()
    file = make_file(object_store, data)
    errors: list = []
    entry: dict = {}
    app = Application.objects.get(pk=issued.application_id)
    steps.normalise_pictures(app, [{"key": "photo", "file_id": str(file.pk)}], actor=None)  # save
    steps._check_picture("photo", str(file.pk), 0, entry, errors)
    file.refresh_from_db()
    assert errors == [] and file.mime_type == "image/jpeg" and file.size_bytes < len(data) / 3
    image = Image.open(io.BytesIO(object_store[file.object_key]))
    assert image.size[0] <= 1200 and image.size[1] <= 1500 and not image.getexif()
    assert image.size == (1125, 1500) or image.size[1] > image.size[0]  # turned upright


def test_the_wizard_refuses_a_photo_that_is_not_an_image(issued, object_store):
    from apps.workflow import steps

    file = make_file(object_store, b"this is a program" * 100, mime="image/jpeg")
    errors: list = []
    assert steps._check_picture("photo", str(file.pk), 0, {}, errors) is False
    assert [e["code"] for e in errors] == ["DOCUMENT_NOT_IMAGE"]


# --- the same safe read on the other cards ---


def test_the_driver_card_and_the_licence_photo_are_cropped_and_safe(
    issued, object_store, real_read
):
    from apps.person import services as person_services
    from apps.person.models import PersonDocument

    owner = owner_of(issued)
    file = make_file(object_store, phone_photo(exif_orientation=None))
    doc = PersonDocument.objects.create(person=owner, doc_type="PHOTO", file=file)
    card = person_services.photo_data_uri(owner)  # 20 x 25 mm (driver card)
    licence = person_services.photo_data_uri(owner, box=(28, 34))
    for uri, ratio in ((card, 20 / 25), (licence, 28 / 34)):
        image = Image.open(io.BytesIO(base64.b64decode(uri.split(",", 1)[1])))
        assert image.format == "JPEG" and abs(image.width / image.height - ratio) < 0.01
    object_store[file.object_key] = object_store[file.object_key][:100_000]
    with pytest.raises(BusinessRuleError) as e:  # cut off: an error, never an empty box
        person_services.photo_data_uri(owner)
    assert e.value.code == "CARD_PHOTO_UNREADABLE"
    doc.delete()
    assert person_services.photo_data_uri(owner) == ""  # no photo at all stays a placeholder


# --- the defective re-print ---


def test_a_super_admin_reprints_a_defective_card_without_a_new_invoice(
    issued, world, person, signatory_set, object_store, django_user_model
):
    from apps.core import settings_store

    reg = issued
    put_photos(reg, object_store, small_jpeg((30, 120, 200)))
    first = card_print.print_card(actor=world.actor, registration=reg)
    invoices_before = Invoice.objects.count()
    admin = person("super_admin", scope=ScopeType.ALL)
    officer = person("officer")
    url = f"{R}{reg.pk}/card-reprint-defect/"

    assert api(officer).post(url, {"reason": "blank box"}, format="json").status_code == 403
    assert api(admin).post(url, {"reason": "  "}, format="json").status_code in (400, 422)
    out = api(admin).post(url, {"reason": "the photo box was empty"}, format="json")
    assert out.status_code == 201, out.content

    assert Invoice.objects.count() == invoices_before  # no fee invoice
    new = DocumentPrint.objects.get(reprint_of=first)
    assert new.invoice_id is None and new.cycle_no == first.cycle_no
    assert new.reprint_reason == "the photo box was empty"
    assert DocumentPrint.objects.filter(registration=reg, doc_type="CARD").first().pk == new.pk
    log = AuditLog.objects.filter(entity="fleet.document_print", entity_id=str(new.pk)).get()
    assert log.after["defective_reprint_of"] == str(first.pk)
    # the citizen's "download card" now gives the new one
    me = django_user_model.objects.create_user(
        "owner@example.com", None, user_type="CITIZEN", person=owner_of(reg)
    )
    settings_store.save_current("CITIZEN_CAN_DOWNLOAD_CARD", True, group="citizen")
    got = api(me).get(f"/api/v1/citizen/vehicles/{reg.vehicle_id}/card/")
    assert got.status_code == 200 and new.file.object_key in got.json()["url"]


def test_there_is_nothing_to_reprint_before_the_first_card(
    issued, world, signatory_set, object_store
):
    with pytest.raises(BusinessRuleError) as e:
        card_print.reprint_defective(actor=world.actor, registration=issued, reason="x")
    assert e.value.code == "CARD_REPRINT_NOTHING"


# --- the reviewer's findings ---


def test_an_unreadable_application_photo_lets_the_officer_upload_a_new_one(
    issued, world, person, signatory_set, object_store, real_read
):
    """The remedy the error message gives works: the cut-off photo no longer hides the new one."""
    reg = issued
    put_photos(reg, object_store, phone_photo()[:3_000_001])  # cut off, as the old read left it
    assert card_print.status(reg)["has_photo"] is False  # so the button is offered
    with pytest.raises(BusinessRuleError) as e:
        card_print.print_card(actor=world.actor, registration=reg)
    assert e.value.code == "CARD_PHOTO_UNREADABLE"

    officer = person("officer")
    upload = make_file(object_store, small_jpeg((40, 160, 90)))
    upload.purpose, upload.uploaded_by = "PERSON_DOC", officer
    upload.save(update_fields=["purpose", "uploaded_by"])
    out = api(officer).post(
        f"{R}{reg.pk}/card-owner-photo/", {"file_id": str(upload.pk)}, format="json"
    )
    assert out.status_code == 201, out.content
    assert card_print.status(reg)["has_photo"] is True
    row = card_print.print_card(actor=world.actor, registration=reg)
    assert photo_box_image(object_store, row).width > 50


def test_the_officers_photo_upload_takes_only_their_own_unused_file(issued, person, object_store):
    from apps.person.models import PersonDocument

    reg = issued
    officer, other = person("officer"), person("officer")
    url = f"{R}{reg.pk}/card-owner-photo/"
    # someone else's file (a person document of another upload) is refused
    foreign = make_file(object_store, small_jpeg((1, 2, 3)))
    foreign.purpose, foreign.uploaded_by = "PERSON_DOC", other
    foreign.save(update_fields=["purpose", "uploaded_by"])
    out = api(officer).post(url, {"file_id": str(foreign.pk)}, format="json")
    assert out.status_code == 422 and out.json()["code"] == "DOCUMENT_NOT_FOUND"
    foreign.refresh_from_db()
    assert foreign.size_bytes == len(object_store[foreign.object_key])  # not re-encoded
    # a file that already is a document of somebody is refused too
    own = make_file(object_store, small_jpeg((9, 9, 9)))
    own.purpose, own.uploaded_by = "PERSON_DOC", officer
    own.save(update_fields=["purpose", "uploaded_by"])
    PersonDocument.objects.create(person=owner_of(reg), doc_type="NID_COPY", file=own)
    assert api(officer).post(url, {"file_id": str(own.pk)}, format="json").status_code == 422
    # a role without the print right is refused before anything
    clerk = person("licence_verification_officer")
    assert api(clerk).post(url, {"file_id": str(own.pk)}, format="json").status_code == 403


def test_a_pdf_cannot_be_attached_as_the_photo_of_a_person(object_store, issued):
    from apps.person import services as person_services

    pdf = make_file(object_store, b"%PDF-1.4 scan", mime="application/pdf")
    pdf.purpose = "PERSON_DOC"
    pdf.save(update_fields=["purpose"])
    with pytest.raises(BusinessRuleError) as e:
        person_services.add_document(
            actor=None, person=owner_of(issued), doc_type="PHOTO", file_id=pdf.pk
        )
    assert e.value.code == "DOCUMENT_NOT_IMAGE"


def test_reading_a_draft_never_rewrites_its_photos_but_saving_it_does(issued, object_store):
    from apps.workflow import steps

    file = make_file(object_store, phone_photo())
    key = file.object_key
    items = [{"key": "photo", "file_id": str(file.pk)}]
    app = Application.objects.get(pk=issued.application_id)
    steps.validate_documents(app, {"items": items})  # what a GET does
    file.refresh_from_db()
    assert file.object_key == key  # untouched
    steps.normalise_pictures(app, items, actor=None)  # what a save does
    file.refresh_from_db()
    assert file.object_key != key and file.size_bytes < 1_000_000


def test_a_second_reprint_links_to_the_newest_print(
    issued, world, person, signatory_set, object_store
):
    put_photos(issued, object_store, small_jpeg((30, 120, 200)))
    admin = person("super_admin", scope=ScopeType.ALL)
    first = card_print.print_card(actor=world.actor, registration=issued)
    one = card_print.reprint_defective(actor=admin, registration=issued, reason="a")
    two = card_print.reprint_defective(actor=admin, registration=issued, reason="b")
    assert one.reprint_of_id == first.pk and two.reprint_of_id == one.pk


def test_a_reprint_with_an_unreadable_photo_makes_no_print(
    issued, world, person, signatory_set, object_store
):
    put_photos(issued, object_store, small_jpeg((30, 120, 200)))
    admin = person("super_admin", scope=ScopeType.ALL)
    card_print.print_card(actor=world.actor, registration=issued)
    put_photos(issued, object_store, b"broken", mime="image/jpeg")
    with pytest.raises(BusinessRuleError) as e:
        card_print.reprint_defective(actor=admin, registration=issued, reason="x")
    assert e.value.code == "CARD_PHOTO_UNREADABLE" and DocumentPrint.objects.count() == 1


# ------------------------------------------------------------------ the independent review of X17


def verified_photo(object_store, owner, colour) -> File:
    from apps.person.models import PersonDocument

    file = make_file(object_store, small_jpeg(colour))
    PersonDocument.objects.create(person=owner, doc_type="PHOTO", file=file, status="VERIFIED")
    return file


def test_after_a_transfer_the_new_owner_never_downloads_the_old_owners_card(
    issued, world, signatory_set, object_store, django_user_model
):
    from apps.core import pii, settings_store
    from apps.fleet import services as fleet_services
    from apps.person.models import Person

    reg = issued
    put_photos(reg, object_store, small_jpeg((30, 120, 200)))
    card_print.print_card(actor=world.actor, registration=reg)
    settings_store.save_current("CITIZEN_CAN_DOWNLOAD_CARD", True, group="citizen")
    buyer = Person.objects.create(
        name_bn="করিম", name_en="KARIM", gender="MALE", date_of_birth="1980-01-01",
        nid_hash=pii.nid_hash("1980123456"), nid_last4="3456",
        nid_encrypted=pii.encrypt("1980123456"),
    )  # fmt: skip
    me = api(
        django_user_model.objects.create_user(
            "b@example.com", None, user_type="CITIZEN", person=buyer
        )
    )
    fleet_services.transfer_ownership(actor=world.actor, vehicle=reg.vehicle, new_owner_id=buyer.pk)
    reg.owner_person = buyer
    reg.save()

    def has_card() -> bool:
        return me.get("/api/v1/citizen/vehicles/").json()[0]["registration"]["has_card"]

    url = f"/api/v1/citizen/vehicles/{reg.vehicle_id}/card/"
    assert has_card() is False and me.get(url).status_code == 404

    verified_photo(object_store, buyer, (200, 20, 20))
    own = card_print.reprint_defective(actor=world.actor, registration=reg, reason="new owner")
    assert has_card() is True and own.file.object_key in me.get(url).json()["url"]


def test_a_draft_never_rewrites_a_file_that_is_not_its_own(issued, object_store):
    from apps.workflow import steps

    paper = ApplicationDocument.objects.filter(application_id=issued.application_id).first()
    used = make_file(object_store, phone_photo())
    ApplicationDocument.objects.filter(pk=paper.pk).update(file=used)
    nid_scan = make_file(object_store, phone_photo())
    File.objects.filter(pk=nid_scan.pk).update(purpose="PERSON_DOC")
    draft = Application.objects.create(type="NEW")
    for file in (used, nid_scan):
        items = [{"key": "photo", "file_id": str(file.pk)}]
        steps.normalise_pictures(draft, items, actor=None)
        key = file.object_key
        file.refresh_from_db()
        assert file.object_key == key and key in object_store


def test_a_wrong_photo_is_replaced_by_a_verified_one_given_after_the_registration(
    issued, world, signatory_set, object_store
):
    put_photos(issued, object_store, small_jpeg((30, 120, 200)))
    card_print.print_card(actor=world.actor, registration=issued)
    right = verified_photo(object_store, owner_of(issued), (220, 10, 10))
    assert selectors.card_photo(issued, owner_of(issued)) == (str(right.pk), "PERSON_DOCUMENT")
    row = card_print.reprint_defective(actor=world.actor, registration=issued, reason="wrong face")
    red, _green, blue = photo_box_image(object_store, row).convert("RGB").getpixel((20, 20))
    assert red > 150 > blue


def test_a_licence_takes_the_newest_readable_photo_and_never_an_empty_box(issued, object_store):
    from apps.person import services as person_services

    owner = owner_of(issued)
    old = verified_photo(object_store, owner, (10, 200, 10))
    new = verified_photo(object_store, owner, (200, 10, 10))
    object_store[new.object_key] = b"not a picture"
    assert person_services.photo_data_uri(owner)  # the older one still reads
    del object_store[new.object_key], object_store[old.object_key]  # the store does not answer
    with pytest.raises(BusinessRuleError) as e:
        person_services.photo_data_uri(owner)
    assert e.value.code == "CARD_PHOTO_UNREADABLE"


def test_a_renewals_fresh_photo_replaces_the_older_one(issued, object_store):
    from apps.person import services as person_services
    from apps.person.models import PersonDocument

    owner = owner_of(issued)
    verified_photo(object_store, owner, (10, 200, 10))
    fresh = make_file(object_store, small_jpeg((200, 10, 10)))
    renewal = Application.objects.create(type="NEW", applicant_person=owner)
    ApplicationDocument.objects.create(application=renewal, doc_type="PHOTO", file=fresh)

    def copy():
        return person_services.copy_photo_from_application(
            actor=None, person=owner, application=renewal
        )

    assert copy().file_id == fresh.pk
    assert copy() is None  # a second run copies nothing
    assert PersonDocument.objects.filter(person=owner, doc_type="PHOTO").count() == 2


def test_the_profile_shows_the_photo_the_card_prints(issued, object_store):
    """The first photo is damaged, so the card prints the next one: the profile shows that one."""
    from apps.person.models import PersonDocument

    owner = owner_of(issued)
    put_photos(issued, object_store, small_jpeg((30, 120, 200)))
    printed_first = selectors.card_photo(issued, owner)
    assert selectors.photo_for_profile(owner) == (printed_first[0], "APPLICATION")
    put_photos(issued, object_store, b"damaged")
    good = make_file(object_store, small_jpeg((10, 200, 10)))
    PersonDocument.objects.create(person=owner, doc_type="PHOTO", file=good, status="VERIFIED")
    assert selectors.photo_for_profile(owner) == (str(good.pk), "PERSON")


def test_a_signature_that_cannot_be_read_stops_the_print(object_store, real_read):
    from apps.workflow import plate_print

    whole = small_jpeg((0, 0, 0))
    file = make_file(object_store, whole)
    info = {"signature_file": file.pk}
    assert plate_print._signature_uri(info).startswith("data:image/jpeg;base64,")
    object_store[file.object_key] = whole[: len(whole) // 2]
    with pytest.raises(BusinessRuleError) as e:
        plate_print._signature_uri(info)
    assert e.value.code == "SIGNATURE_UNREADABLE"
