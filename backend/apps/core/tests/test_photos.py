"""X17: photos and signatures are normalised when attached and read safely when printed."""

import io
import random
from datetime import date

import pytest
from django.core.management import call_command
from PIL import Image

from apps.core import photos, pii, settings_store, storage
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog, File

pytestmark = pytest.mark.django_db


@pytest.fixture
def store(monkeypatch):
    """A fake object store with the **real** read semantics: ``max_bytes + 1`` bytes at most."""
    objects: dict[str, bytes] = {}
    monkeypatch.setattr(
        storage, "put_object", lambda key, data, content_type: objects.__setitem__(key, data)
    )
    monkeypatch.setattr(
        storage, "read_object", lambda key, *, max_bytes: objects[key][: max_bytes + 1]
    )
    monkeypatch.setattr(storage, "delete_object", lambda key: objects.pop(key, None))
    return objects


def noisy(width: int, height: int, mode: str = "RGB") -> Image.Image:
    """Noise compresses badly: a few thousand pixels already make a large file."""
    rnd = random.Random(7)  # noqa: S311 (test data, not a secret)
    data = bytes(rnd.randrange(256) for _ in range(width * height * 3))
    return Image.frombytes("RGB", (width, height), data).convert(mode)


def encode(image: Image.Image, fmt: str, **kw) -> bytes:
    out = io.BytesIO()
    image.save(out, fmt, **kw)
    return out.getvalue()


def stored(store, data: bytes, mime: str, key: str = "core/2026/12/a.jpg") -> File:
    store[key] = data
    return File.objects.create(
        bucket="b",
        object_key=key,
        original_name="p.jpg",
        mime_type=mime,
        size_bytes=len(data),
        sha256="0" * 64,
        purpose="APPLICATION_DOC",
    )


def exif_rotated(width: int, height: int) -> bytes:
    """A landscape JPEG whose EXIF orientation 6 says: turn it clockwise (so it is a portrait)."""
    image = Image.new("RGB", (width, height), (200, 30, 30))
    exif = Image.Exif()
    exif[0x0112] = 6
    return encode(image, "JPEG", exif=exif)


def decode(data: bytes) -> Image.Image:
    image = Image.open(io.BytesIO(data))
    image.load()
    return image


# --- normalise: every input becomes one upright, EXIF-free RGB JPEG within 1200 x 1500 -----------


def test_an_exif_rotated_jpeg_is_turned_upright_and_loses_its_exif():
    out = photos.normalise(exif_rotated(800, 600))
    image = decode(out.data)
    assert (image.width, image.height) == (600, 800)  # upright: the rotation was applied
    assert image.mode == "RGB" and image.format == "JPEG"
    assert not image.getexif() and "exif" not in image.info


def test_a_cmyk_jpeg_becomes_rgb():
    data = encode(noisy(300, 400, "CMYK"), "JPEG")
    assert decode(data).mode == "CMYK"
    assert decode(photos.normalise(data).data).mode == "RGB"


def test_a_large_phone_photo_is_fitted_within_1200_by_1500_and_is_small():
    data = encode(noisy(2400, 3000), "JPEG", quality=95)
    out = photos.normalise(data)
    image = decode(out.data)
    assert image.width <= 1200 and image.height <= 1500
    assert (image.width, image.height) == (out.width, out.height)
    assert round(image.width / image.height, 2) == 0.8  # the proportion is kept


def test_a_png_with_transparency_is_laid_on_white():
    transparent = Image.new("RGBA", (300, 400), (255, 0, 0, 0))
    image = decode(photos.normalise(encode(transparent, "PNG")).data)
    assert image.mode == "RGB" and image.getpixel((150, 200)) == (255, 255, 255)


def test_a_webp_picture_is_converted_to_jpeg():
    image = decode(photos.normalise(encode(noisy(300, 400), "WEBP")).data)
    assert image.format == "JPEG" and (image.width, image.height) == (300, 400)


def test_a_file_that_is_not_an_image_is_refused():
    with pytest.raises(photos.PhotoUnreadable):
        photos.normalise(b"MZ\x90\x00 this is a program, not a picture")
    with pytest.raises(photos.PhotoUnreadable):  # a cut-off picture does not decode either
        photos.normalise(encode(noisy(600, 800), "JPEG", quality=95)[:3000])


def test_heic_is_refused_at_upload_with_the_file_type_message():
    from django.core.files.uploadedfile import SimpleUploadedFile

    from apps.core import files

    heic = b"\x00\x00\x00\x18ftypheic\x00\x00\x00\x00mif1heic" + b"\x00" * 64
    with pytest.raises(BusinessRuleError) as e:
        files.upload(
            actor=None,
            uploaded_file=SimpleUploadedFile("p.heic", heic),
            purpose="APPLICATION_DOC",
        )
    assert e.value.code == "FILE_TYPE_NOT_ALLOWED"


# --- normalise_stored: same file row, new content, audited ---------------------------------------


def test_a_stored_photo_is_replaced_in_place_and_the_original_is_dropped(
    store, django_capture_on_commit_callbacks
):
    original = encode(noisy(1500, 1875), "JPEG", quality=95)
    assert len(original) > 2_000_000
    file = stored(store, original, "image/jpeg")
    pk, old_key = file.pk, file.object_key
    with django_capture_on_commit_callbacks(execute=True):
        assert photos.normalise_stored(actor=None, file=file) is True
    file = File.objects.get(pk=pk)  # the same row, the same id
    assert file.object_key != old_key and old_key not in store  # the original is not kept
    assert file.mime_type == "image/jpeg" and file.size_bytes == len(store[file.object_key])
    assert file.size_bytes < len(original) and file.sha256 != "0" * 64
    log = AuditLog.objects.filter(entity="core.file", entity_id=str(pk), action="UPDATE").get()
    assert log.after and log.before
    assert log.after["normalised"] is True and log.before["object_key"] == old_key


def test_the_original_is_kept_when_the_setting_says_so(store, django_capture_on_commit_callbacks):
    settings_store.save_current(
        "KEEP_ORIGINAL_UPLOADS", True, group="registration", actor=None, reason="test"
    )
    file = stored(store, exif_rotated(800, 600), "image/jpeg")
    old_key = file.object_key
    with django_capture_on_commit_callbacks(execute=True):
        photos.normalise_stored(actor=None, file=file)
    assert old_key in store and file.object_key != old_key


def test_a_second_pass_changes_nothing(store):
    file = stored(store, exif_rotated(800, 600), "image/jpeg")
    assert photos.normalise_stored(actor=None, file=file) is True
    key, size = file.object_key, file.size_bytes
    assert photos.normalise_stored(actor=None, file=file) is False
    assert (file.object_key, file.size_bytes) == (key, size)


def test_a_pdf_is_left_alone(store):
    file = stored(store, b"%PDF-1.4 scan", "application/pdf")
    assert photos.normalise_stored(actor=None, file=file) is False


def test_the_original_survives_a_transaction_that_rolls_back(store):
    """A submission that fails after the picture was normalised keeps the applicant's original:
    the object is deleted only after the commit, and the rolled-back row points at it again."""
    from django.db import transaction

    file = stored(store, exif_rotated(800, 600), "image/jpeg")
    old_key = file.object_key
    with pytest.raises(RuntimeError), transaction.atomic():
        photos.normalise_stored(actor=None, file=file)
        raise RuntimeError("the submission fails later")
    assert old_key in store  # nothing was deleted
    assert File.objects.get(pk=file.pk).object_key == old_key


def test_a_cut_off_picture_is_still_refused_when_weasyprint_has_switched_truncation_on():
    """WeasyPrint sets ImageFile.LOAD_TRUNCATED_IMAGES for the whole process when it is imported;
    the check must not depend on it, and must put the flag back as it found it."""
    from PIL import ImageFile

    cut = encode(noisy(600, 800), "JPEG", quality=95)[:3000]
    previous = ImageFile.LOAD_TRUNCATED_IMAGES
    ImageFile.LOAD_TRUNCATED_IMAGES = True
    try:
        with pytest.raises(photos.PhotoUnreadable):
            photos.normalise(cut)
        assert ImageFile.LOAD_TRUNCATED_IMAGES is True
    finally:
        ImageFile.LOAD_TRUNCATED_IMAGES = previous


def test_a_pdf_is_not_a_photo(store):
    file = stored(store, b"%PDF-1.4 scan", "application/pdf")
    with pytest.raises(BusinessRuleError) as e:
        photos.prepare(actor=None, file=file)
    assert e.value.code == "DOCUMENT_NOT_IMAGE"


def test_is_decodable_reads_but_never_rewrites(store):
    good = stored(store, exif_rotated(800, 600), "image/jpeg", "core/2026/12/g.jpg")
    bad = stored(store, b"not a picture" * 30, "image/jpeg", "core/2026/12/b.jpg")
    gone = File.objects.create(
        bucket="b", object_key="core/2026/12/none.jpg", original_name="n.jpg",
        mime_type="image/jpeg", size_bytes=1, sha256="1" * 64, purpose="APPLICATION_DOC",
    )  # fmt: skip
    before = dict(store)
    assert photos.is_decodable(good) is True and photos.is_decodable(bad) is False
    assert photos.is_decodable(gone) is None  # not judged
    assert store == before and File.objects.get(pk=good.pk).object_key == good.object_key


def test_prepare_answers_not_an_image_for_garbage(store):
    file = stored(store, b"not a picture at all" * 20, "image/png")
    with pytest.raises(BusinessRuleError) as e:
        photos.prepare(actor=None, file=file)
    assert e.value.code == "DOCUMENT_NOT_IMAGE"


# --- the safe read and the crop ------------------------------------------------------------------


def test_a_stored_picture_over_the_limit_is_an_error_not_a_silent_cut(store, monkeypatch):
    data = encode(noisy(900, 1200), "JPEG", quality=95)
    file = stored(store, data, "image/jpeg")
    assert len(data) > 100_000
    with pytest.raises(photos.PhotoUnreadable):  # the old read returned the first bytes, cut off
        photos.read_image(file, max_bytes=100_000)
    monkeypatch.setattr(photos, "MAX_READ_BYTES", 100_000)
    with pytest.raises(BusinessRuleError) as e:
        photos.embed_jpeg_uri(file, box_w=24, box_h=30)
    assert e.value.code == "CARD_PHOTO_UNREADABLE"


def test_bytes_that_do_not_decode_are_never_embedded(store):
    file = stored(store, b"\xff\xd8\xff\xe0 truncated jpeg header only", "image/jpeg")
    with pytest.raises(BusinessRuleError) as e:
        photos.embed_jpeg_uri(file, box_w=24, box_h=30)
    assert e.value.code == "CARD_PHOTO_UNREADABLE"


@pytest.mark.parametrize("box", [(24, 30), (13, 16), (28, 34)])
def test_the_picture_is_cropped_from_the_centre_to_the_box(store, box):
    wide = Image.new("RGB", (900, 600), (255, 255, 255))
    for x in range(300, 600):  # the centre third is black
        for y in range(600):
            wide.putpixel((x, y), (0, 0, 0))
    out = decode(photos.crop_to_box(encode(wide, "JPEG"), box_w=box[0], box_h=box[1]))
    assert abs(out.width / out.height - box[0] / box[1]) < 0.01
    centre = out.convert("RGB").getpixel((out.width // 2, out.height // 2))
    edge = out.convert("RGB").getpixel((2, out.height // 2))
    assert isinstance(centre, tuple) and isinstance(edge, tuple)
    # of the 900 px only the middle 480 are kept: 90 px of white are left either side of the black
    assert centre[0] < 40 and edge[0] > 200 and out.width < 900  # the centre is what is kept


# --- the command ----------------------------------------------------------------------------------


def _document(file: File, nid: str):
    from apps.person.models import Person, PersonDocument

    person = Person.objects.create(
        name_bn="রহিম উদ্দিন",
        name_en="RAHIM UDDIN",
        date_of_birth=date(1985, 1, 1),
        gender="MALE",
        nid_hash=pii.nid_hash(nid),
        nid_last4=nid[-4:],
        nid_encrypted=pii.encrypt(nid),
    )
    return PersonDocument.objects.create(person=person, doc_type="PHOTO", file=file)


def test_normalise_photos_dry_run_changes_nothing_apply_converts_once(store, capsys):
    rotated = stored(store, exif_rotated(800, 600), "image/jpeg", "core/2026/12/r.jpg")
    fine_data = photos.normalise(encode(noisy(300, 400), "JPEG")).data
    fine = stored(store, fine_data, "image/jpeg", "core/2026/12/f.jpg")
    pdf = stored(store, b"%PDF-1.4 x", "application/pdf", "core/2026/12/p.pdf")
    for n, f in enumerate((rotated, fine, pdf)):
        _document(f, f"198512345{n}")
    before = dict(store)

    call_command("normalise_photos", "--dry-run")
    out = capsys.readouterr().out
    assert "WOULD" in out and str(rotated.pk) in out and str(fine.pk) not in out
    assert "SKIP" in out and str(pdf.pk) in out and store == before  # nothing changed

    call_command("normalise_photos", "--apply")
    assert "changed 1" in capsys.readouterr().out
    rotated.refresh_from_db()
    assert rotated.object_key != "core/2026/12/r.jpg"
    assert decode(store[rotated.object_key]).size == (600, 800)
    assert store[fine.object_key] == fine_data  # an already normal file is untouched

    snapshot = dict(store)
    call_command("normalise_photos", "--apply")  # idempotent
    assert "changed 0" in capsys.readouterr().out and store == snapshot


def _store_down(monkeypatch):
    from botocore.exceptions import EndpointConnectionError

    def down(key, *, max_bytes):
        raise EndpointConnectionError(endpoint_url="http://store")

    monkeypatch.setattr(storage, "read_object", down)


def test_a_store_that_does_not_answer_is_not_a_bad_photo(store, monkeypatch):
    good = stored(store, encode(noisy(300, 400), "JPEG"), "image/jpeg")
    lost = stored(store, b"", "image/jpeg", "core/2026/12/lost.jpg")
    del store[lost.object_key]
    assert photos.printable(lost) is False  # the object is gone: a new photo is needed
    _store_down(monkeypatch)
    with pytest.raises(BusinessRuleError) as e:
        photos.embed_jpeg_uri(good, box_w=24, box_h=30)
    assert e.value.code == "PHOTO_STORE_UNAVAILABLE" and e.value.status_code == 503
    assert photos.printable(good) is True and photos.is_decodable(good) is None


def test_normalise_photos_says_in_the_dry_run_which_pictures_are_damaged(store, capsys):
    whole = encode(noisy(300, 400), "JPEG")
    cut = stored(store, whole[: len(whole) // 2], "image/jpeg", "core/2026/12/cut.jpg")
    own = stored(store, exif_rotated(800, 600), "image/jpeg", "core/2026/12/own.jpg")
    person = _document(cut, "1985123499").person
    person.photo_file = own  # the person's own photo is one the card may print as well
    person.save(update_fields=["photo_file"])
    call_command("normalise_photos", "--dry-run")
    lines = capsys.readouterr().out.splitlines()
    assert any(x.startswith("SKIP") and str(cut.pk) in x and "unreadable" in x for x in lines)
    assert any(x.startswith("WOULD") and str(own.pk) in x for x in lines)
