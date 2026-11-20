import hashlib
import io
import re
import zipfile
from typing import Any
from urllib.parse import parse_qs, urlparse

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APIClient

from apps.core import files, storage
from apps.core.enums import FilePurpose
from apps.core.exceptions import BusinessRuleError
from apps.core.models import File
from apps.iam.models import User

pytestmark = pytest.mark.django_db

PDF = b"%PDF-1.7\n" + b"x" * 400 + b"\n%%EOF"
JPEG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00" + b"\x00" * 300
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + b"\x00" * 300
WEBP = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"\x00" * 300
EXE = b"MZ\x90\x00\x03\x00\x00\x00" + b"\x00" * 400


def xlsx_bytes() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("xl/workbook.xml", "<workbook/>")
    return buf.getvalue()


class FakeS3:
    def __init__(self) -> None:
        self.objects: dict[str, dict[str, Any]] = {}
        self.deleted: list[str] = []

    def put_object(self, *, Bucket: str, Key: str, Body: bytes, ContentType: str) -> None:
        self.objects[Key] = {"bucket": Bucket, "body": Body, "type": ContentType}

    def delete_object(self, *, Bucket: str, Key: str) -> None:
        self.deleted.append(Key)
        self.objects.pop(Key, None)


@pytest.fixture
def s3(monkeypatch):
    fake = FakeS3()
    monkeypatch.setattr(storage, "internal_client", lambda: fake)
    return fake


@pytest.fixture
def staff(grant):
    user = User.objects.create_user("staff@dscc.local", "pw-12345-test", user_type="STAFF")
    grant(user, "file.upload", "audit.view", "page.audit")
    return user


@pytest.fixture
def citizen():
    return User.objects.create_user("citizen@example.com", "pw-12345-test", user_type="CITIZEN")


def upload(content, name="doc.pdf", purpose=FilePurpose.PERSON_DOC, actor=None):
    return files.upload(
        actor=actor, uploaded_file=SimpleUploadedFile(name, content), purpose=purpose
    )


@pytest.mark.parametrize(
    ("content", "mime", "ext"),
    [
        (PDF, "application/pdf", "pdf"),
        (JPEG, "image/jpeg", "jpg"),
        (PNG, "image/png", "png"),
        (WEBP, "image/webp", "webp"),
    ],
)
def test_valid_files_are_accepted_and_typed_by_content(s3, staff, content, mime, ext):
    record = upload(content, name="whatever.bin", actor=staff)
    assert record.mime_type == mime
    assert record.object_key.endswith(f".{ext}")  # extension comes from the content, not the name
    assert record.size_bytes == len(content)
    assert record.sha256 == hashlib.sha256(content).hexdigest()
    assert record.uploaded_by == staff and record.created_by == staff
    stored = s3.objects[record.object_key]
    assert stored["body"] == content and stored["type"] == mime


def test_object_key_layout_is_app_year_month_uuid(s3, staff):
    key = upload(PDF, actor=staff).object_key
    assert re.fullmatch(r"core/\d{4}/\d{2}/[0-9a-f-]{36}\.pdf", key)


def test_spoofed_extension_is_refused(s3, staff):
    with pytest.raises(BusinessRuleError) as exc:
        upload(EXE, name="invoice.pdf", actor=staff)  # an .exe renamed to .pdf
    assert exc.value.code == "FILE_TYPE_NOT_ALLOWED"
    assert exc.value.message_bn and exc.value.message_en
    assert not s3.objects and not File.objects.exists()


def test_a_real_pdf_named_exe_is_accepted_but_name_is_only_a_label(s3, staff):
    record = upload(PDF, name="C:\\evil\\path/../scan.exe", actor=staff)
    assert record.original_name == "scan.exe"  # path parts stripped
    assert record.mime_type == "application/pdf"


def test_empty_file_is_refused(s3):
    with pytest.raises(BusinessRuleError) as exc:
        upload(b"")
    assert exc.value.code == "FILE_EMPTY"


@override_settings(FILE_MAX_MB=1)
def test_oversize_file_is_refused(s3):
    with pytest.raises(BusinessRuleError) as exc:
        upload(PDF + b"0" * (1024 * 1024))
    assert exc.value.code == "FILE_TOO_LARGE"
    assert "1" in exc.value.message_en and "১" in exc.value.message_bn
    assert not s3.objects


@override_settings(FILE_MAX_MB=1)
def test_file_exactly_at_the_limit_is_accepted(s3):
    assert upload(PDF + b"0" * (1024 * 1024 - len(PDF))).size_bytes == 1024 * 1024


def test_csv_and_xlsx_only_for_import(s3, staff):
    csv = "নাম,সংখ্যা\nরহিম,১\n".encode()
    record = upload(csv, name="rows.csv", purpose=FilePurpose.IMPORT, actor=staff)
    assert record.mime_type == "text/csv" and record.object_key.endswith(".csv")
    sheet = upload(xlsx_bytes(), name="rows.xlsx", purpose=FilePurpose.IMPORT, actor=staff)
    assert sheet.object_key.endswith(".xlsx")
    for purpose in (FilePurpose.PERSON_DOC, FilePurpose.EVIDENCE):
        with pytest.raises(BusinessRuleError):
            upload(csv, name="rows.csv", purpose=purpose)
        with pytest.raises(BusinessRuleError):
            upload(xlsx_bytes(), name="rows.xlsx", purpose=purpose)


def test_csv_needs_a_csv_name_and_text_content(s3):
    with pytest.raises(BusinessRuleError):
        upload(b"a,b\n1,2\n", name="rows.txt", purpose=FilePurpose.IMPORT)
    with pytest.raises(BusinessRuleError):
        upload(b"\xff\xfe\x00binary", name="rows.csv", purpose=FilePurpose.IMPORT)


def test_orphan_object_is_removed_when_the_row_cannot_be_saved(s3, monkeypatch):
    def boom(self, *a, **k):
        raise RuntimeError("db down")

    monkeypatch.setattr(File, "save", boom)
    with pytest.raises(RuntimeError):
        upload(PDF)
    assert not s3.objects and len(s3.deleted) == 1


def test_orphan_cleanup_failure_does_not_hide_the_original_error(s3, monkeypatch):
    monkeypatch.setattr(
        File, "save", lambda self, *a, **k: (_ for _ in ()).throw(RuntimeError("db"))
    )
    monkeypatch.setattr(s3, "delete_object", lambda **k: (_ for _ in ()).throw(OSError("s3 down")))
    with pytest.raises(RuntimeError, match="db"):
        upload(PDF)


def test_access_rules(s3, staff, citizen):
    owner = User.objects.create_user("own@example.com", "pw-12345-test", user_type="CITIZEN")
    record = upload(PDF, actor=owner)
    assert files.can_access(owner, record)  # uploader
    assert files.can_access(staff, record)  # staff
    assert not files.can_access(citizen, record)  # another non-staff user
    from django.contrib.auth.models import AnonymousUser

    assert not files.can_access(AnonymousUser(), record)


# ---------------------------------------------------------------- API


def client_for(user=None):
    client = APIClient()
    if user:
        client.force_authenticate(user)
    return client


def post(client, content=PDF, name="doc.pdf", purpose="PERSON_DOC"):
    return client.post(
        "/api/v1/core/files/",
        {"file": SimpleUploadedFile(name, content), "purpose": purpose},
        format="multipart",
    )


def test_upload_api_returns_metadata(s3, staff):
    resp = post(client_for(staff))
    assert resp.status_code == 201
    body = resp.json()
    assert set(body) == {"id", "original_name", "mime_type", "size_bytes", "sha256", "purpose"}
    assert body["sha256"] == hashlib.sha256(PDF).hexdigest()
    assert File.objects.get(pk=body["id"]).uploaded_by == staff


def test_upload_api_refuses_a_disguised_exe_with_the_bilingual_envelope(s3, staff):
    resp = post(client_for(staff), content=EXE, name="scan.pdf")
    assert resp.status_code == 422
    body = resp.json()
    assert body["type"] == "business_rule" and body["code"] == "FILE_TYPE_NOT_ALLOWED"
    assert body["message_bn"] and body["message_en"]


def test_upload_api_validation_and_auth(s3, staff, citizen):
    assert post(client_for(staff), purpose="NOPE").status_code == 400
    assert (
        client_for(staff)
        .post("/api/v1/core/files/", {"purpose": "OTHER"}, format="multipart")
        .status_code
        == 400
    )
    assert post(client_for()).status_code == 401
    assert (
        post(client_for(citizen)).status_code == 403
    )  # TODO(P1.2): citizens upload via their own endpoints


def test_url_api_presigns_for_the_public_endpoint_with_five_minutes(s3, staff, settings):
    settings.S3_PUBLIC_ENDPOINT = "http://localhost:9002"
    settings.S3_ACCESS_KEY, settings.S3_SECRET_KEY = "access", "secret"
    record = upload(PDF, name="স্ক্যান কপি.pdf", actor=staff)
    resp = client_for(staff).get(f"/api/v1/core/files/{record.pk}/url/")
    assert resp.status_code == 200
    url = urlparse(resp.json()["url"])
    assert f"{url.scheme}://{url.netloc}" == "http://localhost:9002"
    assert url.path == f"/{settings.S3_BUCKET}/{record.object_key}"
    query = parse_qs(url.query)
    assert query["X-Amz-Expires"] == ["300"]
    assert "X-Amz-Signature" in query
    assert "filename*=UTF-8''" in query["response-content-disposition"][0]
    assert resp.json()["expires_at"]


def test_url_api_access_control(s3, staff, citizen):
    record = upload(PDF, actor=staff)
    assert client_for(citizen).get(f"/api/v1/core/files/{record.pk}/url/").status_code == 404
    assert client_for().get(f"/api/v1/core/files/{record.pk}/url/").status_code == 401
    own = upload(PDF, actor=citizen)
    assert (
        client_for(citizen).get(f"/api/v1/core/files/{own.pk}/url/").status_code == 200
    )  # uploader
    missing = client_for(staff).get("/api/v1/core/files/00000000-0000-0000-0000-000000000000/url/")
    assert missing.status_code == 404 and missing.json()["type"] == "not_found"


def test_content_disposition_has_an_ascii_fallback():
    header = storage.content_disposition('বিল"1.pdf')
    assert header.startswith('attachment; filename="1.pdf"')
    assert "filename*=UTF-8''" in header
    assert storage.content_disposition("বাংলা.pdf").startswith('attachment; filename="')
