"""A file's bytes for the mobile app (M3.3), which need not reach the file store itself. The caller
has checked that the citizen may have it."""

from django.http import HttpResponse
from rest_framework.exceptions import NotFound

from apps.core import files, storage
from apps.core.models import File


def content(record: File | None) -> HttpResponse:
    if record is None:
        raise NotFound()
    response = HttpResponse(
        storage.read_object(record.object_key, max_bytes=files.max_bytes()),
        content_type=record.mime_type,
    )
    response["Cache-Control"] = "private, no-store"
    response["Content-Disposition"] = storage.content_disposition(record.original_name)
    return response
