"""MinIO / S3 access: uploads and deletes use the internal endpoint; download links are presigned
for the endpoint the browser can reach (``S3_PUBLIC_ENDPOINT``). Other code uses ``files.py``.
"""

import uuid
from datetime import datetime, timedelta
from typing import Any
from urllib.parse import quote, urlsplit, urlunsplit

import boto3
from botocore.config import Config
from django.conf import settings
from django.utils import timezone


def _make_client(endpoint_url: str) -> Any:
    return boto3.client(
        "s3",
        endpoint_url=endpoint_url,
        aws_access_key_id=settings.S3_ACCESS_KEY,
        aws_secret_access_key=settings.S3_SECRET_KEY,
        region_name="us-east-1",
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "path"},
            connect_timeout=5,
            read_timeout=30,
            retries={"max_attempts": 2},
        ),
    )


def internal_client() -> Any:
    return _make_client(settings.S3_ENDPOINT)


def public_client() -> Any:
    """Signs the links the browser follows. A path in the public address (the site is served under
    a prefix) is not signed: the front proxy strips it before the file store sees the request, and
    the store checks the signature against the path it receives (X10.6)."""
    parts = urlsplit(settings.S3_PUBLIC_ENDPOINT)
    return _make_client(urlunsplit((parts.scheme, parts.netloc, "", "", "")))


def _under_public_path(url: str) -> str:
    """Put the public address's path (``/erickshaw``) in front of a signed link."""
    prefix = urlsplit(settings.S3_PUBLIC_ENDPOINT).path.rstrip("/")
    if not prefix:
        return url
    parts = urlsplit(url)
    return urlunsplit(parts._replace(path=prefix + parts.path))


def build_object_key(app: str, extension: str, *, now: datetime | None = None) -> str:
    """``<app>/<yyyy>/<mm>/<uuid>.<ext>``: random, never derived from the user's file name."""
    now = now or timezone.localtime()
    return f"{app}/{now:%Y}/{now:%m}/{uuid.uuid4()}.{extension}"


def put_object(key: str, data: bytes, content_type: str) -> None:
    internal_client().put_object(
        Bucket=settings.S3_BUCKET, Key=key, Body=data, ContentType=content_type
    )


def read_object(key: str, *, max_bytes: int) -> bytes:
    """Content of a stored object (at most ``max_bytes``; used for CSV imports)."""
    body = internal_client().get_object(Bucket=settings.S3_BUCKET, Key=key)["Body"]
    data: bytes = body.read(max_bytes + 1)
    return data


def delete_object(key: str) -> None:
    internal_client().delete_object(Bucket=settings.S3_BUCKET, Key=key)


def content_disposition(filename: str, *, inline: bool = False) -> str:
    """Attachment (or, for the viewer, inline) header that survives Bangla names (RFC 5987
    ``filename*`` + ASCII fallback)."""
    ascii_name = filename.encode("ascii", "ignore").decode().replace('"', "") or "download"
    kind = "inline" if inline else "attachment"
    return f"{kind}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename)}"


def presign_get(
    key: str, filename: str, *, expires: int | None = None, inline: bool = False
) -> tuple[str, datetime]:
    """(url, expires_at) for a GET valid ``FILE_URL_EXPIRES_SECONDS`` (5 minutes). ``inline`` asks
    the browser to show the file (the document viewer) instead of downloading it."""
    expires = expires or settings.FILE_URL_EXPIRES_SECONDS
    url = public_client().generate_presigned_url(
        "get_object",
        Params={
            "Bucket": settings.S3_BUCKET,
            "Key": key,
            "ResponseContentDisposition": content_disposition(filename, inline=inline),
        },
        ExpiresIn=expires,
    )
    return _under_public_path(url), timezone.now() + timedelta(seconds=expires)
