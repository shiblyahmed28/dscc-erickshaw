# ruff: noqa: F811
"""W5.3: Form-1 — the Bangla input rule, the education list, the applicant's battery, the quality
of the uploaded pictures, the signature and the Schedule I PDF."""

import io

import pytest
from django.core.management import call_command
from pypdf import PdfReader
from rest_framework.test import APIClient

from apps.core import language, pii
from apps.core.i18n import bn_digits
from apps.core.models import File
from apps.person.serializers import PersonWriteSerializer
from apps.workflow import form1, services, steps, upload_quality
from apps.workflow.enums import ApplicationState as S
from apps.workflow.enums import Flag
from apps.workflow.tests import factories as f
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import object_store  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def fees(db):
    call_command("seed_fees", verbosity=0)


def _set(code, value, actor):
    from apps.core import settings_registry, settings_store

    group = settings_registry.get_def(code).group
    settings_store.save_current(code, value, group=group, actor=actor)


def png(width=800, height=600, *, sharp=True) -> bytes:
    """A synthetic picture: a fine checkerboard (sharp) or the same picture blurred."""
    from PIL import Image, ImageDraw, ImageFilter

    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    for x in range(0, width, 8):
        for y in range(0, height, 8):
            if (x // 8 + y // 8) % 2 == 0:
                draw.rectangle([x, y, x + 7, y + 7], fill="black")
    if not sharp:
        image = image.filter(ImageFilter.GaussianBlur(14))
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


def stored_image(store, data: bytes, name: str) -> File:
    file = f.app_file(mime="image/png")
    store[file.object_key] = data
    file.sha256 = f"{abs(hash(name)):064x}"[:64]
    file.save()
    return file


# ------------------------------------------------------------------ the Bangla rule


def test_latin_letters_are_refused_in_bangla_fields_but_digits_and_punctuation_are_not(admin=None):
    assert language.violates("Rahim") and language.violates("রহিম Uddin")
    assert not language.violates("রহিম উদ্দিন") and not language.violates("বাড়ি ১২, রোড ৩/এ")
    assert not language.violates("")


def test_the_person_serializer_applies_the_rule_to_the_bangla_fields_only():
    base = {"name_bn": "রহিম", "date_of_birth": "1988-03-12", "gender": "MALE"}
    ok = PersonWriteSerializer(data={**base, "name_en": "RAHIM", "mobile": "01712344521"})
    assert ok.is_valid(), ok.errors  # the English name and the mobile stay English
    for field in ("name_bn", "father_name", "mother_name", "present_address_line"):
        bad = PersonWriteSerializer(data={**base, field: "Rahim"})
        assert not bad.is_valid() and field in bad.errors
        assert bad.errors[field][0].code == "bangla_only"


def test_the_citizen_profile_follows_the_same_rule():
    from apps.citizen.serializers import LinkProfileSerializer

    data = {
        "name_bn": "Rahim",
        "date_of_birth": "1988-03-12",
        "gender": "MALE",
        "nid": "9991234567",
    }
    bad = LinkProfileSerializer(data=data)
    assert not bad.is_valid() and bad.errors["name_bn"][0].code == "bangla_only"


def test_the_setting_switches_the_rule_off(world):
    from apps.core import settings_registry

    _set("INPUT_LANGUAGE", "BN_EN", world.actor)
    assert settings_registry.get_def("INPUT_LANGUAGE").default == "BN_ONLY"
    assert not language.violates("Rahim")
    assert PersonWriteSerializer(
        data={"name_bn": "Rahim", "date_of_birth": "1988-03-12", "gender": "MALE"}
    ).is_valid()


def test_the_owner_step_names_the_field(world):
    app = world.draft()
    owner = f.owner_new(name_bn="Rahim Uddin")
    _, result = services.save_step(actor=world.actor, application=app, step="owner", data=owner)
    assert [(e["code"], e["field"]) for e in result.errors] == [("BANGLA_ONLY", "person.name_bn")]
    assert result.errors[0]["message_bn"] and result.errors[0]["message_en"]
    # (the garage name check went with the typed garage, X2.2: a garage is only picked)


# ------------------------------------------------------------------ education


def test_the_education_list_is_schedule_one_item_nine():
    from apps.person.enums import Education

    assert [c for c, _ in Education.choices] == [
        "NONE", "PSC", "JSC", "SSC", "HSC", "DIPLOMA", "HONOURS", "MASTERS", "PHD", "OTHER",
    ]  # fmt: skip
    ok = PersonWriteSerializer(
        data={
            "name_bn": "রহিম",
            "date_of_birth": "1988-03-12",
            "gender": "MALE",
            "education": "OTHER",
            "education_other": "কারিগরি প্রশিক্ষণ",
        }
    )
    assert ok.is_valid(), ok.errors


def test_the_old_education_values_map_onto_the_new_list():
    import importlib

    from django.apps import apps as registry

    from apps.person.models import Person
    from apps.person.tests.factories import make_person

    migration = importlib.import_module("apps.person.migrations.0007_w53_education_map")
    one = make_person(None)
    two = make_person(None)
    Person.objects.filter(pk=one.pk).update(education="PRIMARY")
    Person.objects.filter(pk=two.pk).update(education="BACHELOR")
    migration._apply(migration.FORWARD)(registry, None)
    assert Person.objects.get(pk=one.pk).education == "PSC"
    assert Person.objects.get(pk=two.pk).education == "HONOURS"
    migration._apply(migration.BACKWARD)(registry, None)
    assert Person.objects.get(pk=one.pk).education == "PRIMARY"


# ------------------------------------------------------------------ the applicant's battery


def test_the_applicants_battery_is_kept_and_checked(world):
    app = world.draft()
    veh = f.vehicle_new(world.model.pk)
    good = {**veh, "applicant_battery": {"serial_no": "BAT-778", "capacity_ah": "100"}}
    _, result = services.save_step(actor=world.actor, application=app, step="vehicle", data=good)
    assert result.valid and result.data["applicant_battery"] == {
        "serial_no": "BAT-778",
        "capacity_ah": "100.00",
    }
    for battery in (
        {"capacity_ah": "0"},
        {"capacity_ah": "abc"},
        {"serial_no": "x" * 81},
    ):
        _, bad = services.save_step(
            actor=world.actor,
            application=app,
            step="vehicle",
            data={**veh, "applicant_battery": battery},
        )
        assert any(e["code"] == "FIELD_INVALID" for e in bad.errors), battery


# ------------------------------------------------------------------ uploads: quality and signature


def test_the_sharpness_score_tells_a_sharp_picture_from_a_blurred_one():
    sharp = upload_quality.measure(png(sharp=True))
    blurred = upload_quality.measure(png(sharp=False))
    assert (sharp.width, sharp.height) == (800, 600)
    assert sharp.sharpness > 20 > blurred.sharpness


def test_too_small_and_blurred_pictures_are_caught_by_the_documents_step(world, object_store):
    app = world.draft()
    docs = f.documents_full()
    nid = stored_image(object_store, png(300, 200), "tiny-nid")
    sig = stored_image(object_store, png(400, 120), "sig")
    photo_1 = stored_image(object_store, png(800, 600, sharp=False), "blur-1")
    photo_2 = stored_image(object_store, png(800, 600), "ok-2")
    docs["items"] = [
        {"key": "nid_copy", "file_id": str(nid.pk)},
        {"key": "photo", "file_id": str(photo_1.pk)},
        {"key": "photo", "file_id": str(photo_2.pk)},
        {"key": "signature", "file_id": str(sig.pk)},
        {"key": "signed_form", "file_id": str(f.app_file().pk)},
    ]
    _, result = services.save_step(actor=world.actor, application=app, step="documents", data=docs)
    small = [e for e in result.errors if e["code"] == "DOCUMENT_TOO_SMALL"]
    assert len(small) == 1 and small[0]["field"] == "items.0.file_id"
    assert "300" in small[0]["message_en"] and "600" in small[0]["message_en"]
    assert small[0]["message_en"].startswith(steps.DOCUMENT_NAMES["nid_copy"][1])  # which paper
    assert [w["flag"] for w in result.warnings if w["flag"] == Flag.DOCUMENT_BLURRY]
    assert result.data["items"][1]["quality"]["sharpness"] < 20  # the figures are kept


def test_the_limits_come_from_the_settings(world, object_store):
    app = world.draft()
    _set("DOC_MIN_WIDTH_PX", 250, world.actor)
    _set("DOC_MIN_HEIGHT_PX", 150, world.actor)
    _set("DOC_BLUR_MIN_SCORE", 0, world.actor)  # the blur check off
    docs = f.documents_full()
    nid = stored_image(object_store, png(300, 200), "nid-300")
    blurry = stored_image(object_store, png(800, 600, sharp=False), "blur-photo")
    docs["items"][0] = {"key": "nid_copy", "file_id": str(nid.pk)}
    docs["items"][1] = {"key": "photo", "file_id": str(blurry.pk)}
    _, result = services.save_step(actor=world.actor, application=app, step="documents", data=docs)
    assert not [e for e in result.errors if e["code"] == "DOCUMENT_TOO_SMALL"]
    assert not [w for w in result.warnings if w["flag"] == Flag.DOCUMENT_BLURRY]


def test_a_photo_or_signature_must_be_a_picture_but_an_nid_copy_may_be_a_pdf(world):
    app = world.draft()
    docs = f.documents_full()
    docs["items"][1] = {"key": "photo", "file_id": str(f.app_file().pk)}  # a PDF photo
    docs["items"][3] = {"key": "signature", "file_id": str(f.app_file().pk)}  # a PDF signature
    _, result = services.save_step(actor=world.actor, application=app, step="documents", data=docs)
    codes = [(e["code"], e["field"]) for e in result.errors]
    assert ("DOCUMENT_NOT_IMAGE", "items.1.file_id") in codes
    assert ("DOCUMENT_NOT_IMAGE", "items.3.file_id") in codes
    assert not any(field == "items.0.file_id" for _, field in codes)  # the PDF NID copy is fine


def test_a_picture_that_cannot_be_read_is_not_judged(world):
    app = world.draft()  # the factory files are not in the object store
    _, result = services.save_step(
        actor=world.actor, application=app, step="documents", data=f.documents_full()
    )
    assert result.valid and not result.warnings[1:]


def test_the_signature_is_a_required_document(world):
    app = world.draft()
    docs = f.documents_full()
    docs["items"] = [i for i in docs["items"] if i["key"] != "signature"]
    _, result = services.save_step(actor=world.actor, application=app, step="documents", data=docs)
    assert ("DOCUMENT_MISSING", "items.signature") in [
        (e["code"], e["field"]) for e in result.errors
    ]


# ------------------------------------------------------------------ the Form-1 PDF


def pdf_text(file: File, store) -> str:
    return "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(store[file.object_key])).pages)


# English may show only where the value comes from the data (items 2, 10, 12, 13, 14, numbers)
DATA_KEYS = (
    "application_no", "name_en", "nid", "maker", "model_name", "chassis_no", "motor_no",
    "insurance_policy_no", "battery_serial", "battery_capacity_ah", "form_receipt_no",
)  # fmt: skip


def assert_no_english(text: str, *, ctx: dict) -> None:
    import re

    rest = text
    for key in DATA_KEYS:
        value = str(ctx.get(key) or "")
        if value:
            rest = rest.replace(value, " ")
    leftovers = re.findall(r"[A-Za-z]{2,}", rest)
    assert not leftovers, f"English text on Form-1 that is not data: {leftovers}"


def submitted(world, store, django_capture_on_commit_callbacks, owner=None):
    app = world.fill(world.draft(), **({"owner": owner} if owner else {}))
    form = dict(app.form_data)
    form["vehicle"]["vehicle"]["insurance_policy_no"] = "INS-2026-77"
    form["vehicle"]["applicant_battery"] = {"serial_no": "BAT-778", "capacity_ah": "100.00"}
    app.form_data = form
    app.save()
    with django_capture_on_commit_callbacks(execute=True):
        return services.submit_application(actor=world.actor, application=app)


def test_submitting_makes_a_schedule_one_pdf_and_the_status_is_fitness_fee_due(
    world, object_store, django_capture_on_commit_callbacks
):
    owner = f.owner_new()
    nid = owner["person"]["nid"]
    app = submitted(world, object_store, django_capture_on_commit_callbacks, owner=owner)
    app.refresh_from_db()
    assert app.state == S.FITNESS_FEE_DUE and app.form1_file_id and app.form1_generated_at
    text = pdf_text(app.form1_file, object_store)
    person_ = app.applicant_person
    for expected in (
        app.application_no,
        app.vehicle.chassis_no,
        app.vehicle.motor_no,
        "INS-2026-77",
        person_.name_en,
        nid,  # item 10: the NID in full (ADR-X01)
    ):
        assert expected in text, expected
    assert "•" not in text
    assert_no_english(text, ctx=form1.build_context(app))


def test_the_pdf_carries_every_item_and_the_signature_picture(
    world, object_store, django_capture_on_commit_callbacks
):
    app = world.fill(world.draft())
    sig = stored_image(object_store, png(400, 120), "form1-sig")
    from apps.workflow.models import ApplicationDocument

    form = dict(app.form_data)
    form["documents"]["items"] = [
        i for i in form["documents"]["items"] if i["key"] != "signature"
    ] + [{"key": "signature", "file_id": str(sig.pk)}]
    app.form_data = form
    app.save()
    with django_capture_on_commit_callbacks(execute=True):
        done = services.submit_application(actor=world.actor, application=app)
    done.refresh_from_db()  # the PDF link is saved by the after-commit step
    assert ApplicationDocument.objects.filter(application=done, subtype="SIGNATURE").exists()
    ctx = form1.build_context(done)
    assert ctx["signature"].startswith("data:image/png;base64,")
    assert ctx["name_bn"] == done.applicant_person.name_bn
    from apps.core.i18n import bn_digits

    assert ctx["age_bn"] == bn_digits(
        form1.age_on(done.applicant_person.date_of_birth, ctx_day(done))
    )
    assert ctx["nid"] == pii.plain_nid(done.applicant_person)
    assert ctx["education_bn"]  # item 9
    assert ctx["capacity_bn"] == bn_digits(4)
    reader = PdfReader(io.BytesIO(object_store[done.form1_file.object_key]))
    assert len(reader.pages) >= 1
    images = [img for page in reader.pages for img in page.images]
    assert images  # the signature picture is on the page


def ctx_day(app):
    from django.utils import timezone

    return timezone.localdate(app.submitted_at)


def test_the_form1_link_is_audited_and_the_pdf_is_made_on_request_if_missing(
    world, object_store, person, django_capture_on_commit_callbacks
):
    from apps.core.models import AuditLog

    app = world.fill(world.draft())
    done = services.submit_application(actor=world.actor, application=app)  # no commit callbacks
    done.refresh_from_db()
    assert done.form1_file_id is None
    admin = person("dscc_admin")
    api = APIClient()
    api.force_authenticate(admin)
    res = api.get(f"/api/v1/workflow/applications/{done.pk}/form1/")
    assert res.status_code == 200 and res.json()["url"].startswith("https://files.test/")
    done.refresh_from_db()
    assert done.form1_file_id is not None
    assert AuditLog.objects.filter(entity="workflow.form1", entity_id=str(done.pk)).count() == 2
    draft = world.draft()
    assert api.get(f"/api/v1/workflow/applications/{draft.pk}/form1/").status_code == 404


def test_a_pdf_that_cannot_be_made_never_undoes_the_submission(world, monkeypatch, object_store):
    def broken(*args, **kwargs):
        raise RuntimeError("no fonts")

    monkeypatch.setattr(form1.pdf, "render", broken)
    app = world.fill(world.draft())
    done = services.submit_application(actor=world.actor, application=app)
    form1.render_after_commit(done.pk)  # logged, not raised
    done.refresh_from_db()
    assert done.state == S.FITNESS_FEE_DUE and done.form1_file_id is None


def test_the_full_address_is_built_with_the_ward_number_in_bangla(world):
    from apps.geo.address import ResolvedAddress

    resolved = ResolvedAddress(ward=world.ward, address_line="বাড়ি ১২, সড়ক ৩")
    assert resolved.text == f"বাড়ি ১২, সড়ক ৩, ওয়ার্ড নং {bn_digits(world.ward.number)}"
    assert not language.has_latin_letters(resolved.text)


def test_items_seven_and_eight_print_the_built_address(
    world, object_store, django_capture_on_commit_callbacks
):
    app = submitted(world, object_store, django_capture_on_commit_callbacks)
    app.refresh_from_db()
    person_ = app.applicant_person
    person_.present_address = "বাড়ি ১২, সড়ক ৩, ধানমন্ডি, ওয়ার্ড নং ১৫"
    person_.permanent_address = "গ্রাম কাজীপুর, কুমিল্লা"
    person_.save()
    ctx = form1.build_context(app)
    assert ctx["present_address"].endswith("ওয়ার্ড নং ১৫")
    assert ctx["permanent_address"] == "গ্রাম কাজীপুর, কুমিল্লা"


def test_every_registration_paper_has_a_name_for_its_message():
    """Manual testing: the Bangla message read "প্রয়োজনীয় নথি নেই: photo"."""
    from apps.workflow import required_documents as rd

    keys = {d.key for papers in rd.REQUIRED.values() for d in papers}
    assert keys <= set(rd.NAMES)
