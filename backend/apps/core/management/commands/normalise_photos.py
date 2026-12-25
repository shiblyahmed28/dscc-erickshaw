"""Re-encode every stored PHOTO and SIGNATURE file that is not yet the normalised JPEG (X17).

``--dry-run`` (the default) lists what would change and changes nothing; ``--apply`` converts the
files that are too large, of another type, rotated by EXIF, CMYK or carry EXIF, and writes a line
per file. A second run finds nothing to do. The ``core_file`` rows keep their ids, so every
document keeps pointing at its picture.
"""

from typing import Any

from django.core.management.base import BaseCommand

from apps.core import photos, storage
from apps.core.models import File


def photo_file_ids() -> list[Any]:
    """Files that are an application's PHOTO or SIGNATURE, or a person's PHOTO (paper or own)."""
    from django.db.models import Q

    from apps.person.models import Person, PersonDocument
    from apps.workflow.models import ApplicationDocument

    ids: set[Any] = set(
        ApplicationDocument.objects.filter(
            Q(doc_type="PHOTO") | Q(doc_type="OTHER", subtype="SIGNATURE"), file__isnull=False
        ).values_list("file_id", flat=True)
    )
    ids |= set(PersonDocument.objects.filter(doc_type="PHOTO").values_list("file_id", flat=True))
    ids |= set(Person.objects.filter(photo_file__isnull=False).values_list("photo_file", flat=True))
    return sorted(ids, key=str)


def reason(file: File) -> str | None:
    """Why the file would change, "unreadable" or "not an image"; None when it is already fine."""
    if file.mime_type not in photos.IMAGE_MIMES:
        return "not an image"
    try:
        data = storage.read_object(file.object_key, max_bytes=photos.MAX_READ_BYTES)
    except Exception:
        return "unreadable"
    if len(data) > photos.MAX_READ_BYTES:
        return "unreadable"
    try:
        if not photos.needs_normalising(file, data):
            return None
        photos.normalise(data)  # a damaged picture cannot be fixed: say so in the dry run too
        return "re-encode"
    except Exception:
        return "unreadable"


class Command(BaseCommand):
    help = "Normalise stored photos and signatures (dry run unless --apply)."

    def add_arguments(self, parser: Any) -> None:
        group = parser.add_mutually_exclusive_group()
        group.add_argument("--dry-run", action="store_true", help="list only (the default)")
        group.add_argument("--apply", action="store_true", help="convert the files")

    def handle(self, *args: Any, **options: Any) -> None:
        apply = bool(options["apply"])
        changed = skipped = failed = fine = 0
        for file in File.objects.filter(pk__in=photo_file_ids()).order_by("created_at"):
            why = reason(file)
            if why is None:
                fine += 1
                continue
            if why != "re-encode":
                skipped += 1
                self.stdout.write(f"SKIP  {file.pk}  {file.size_bytes:>9} B  {why}")
                continue
            if not apply:
                changed += 1
                self.stdout.write(f"WOULD {file.pk}  {file.size_bytes:>9} B  {file.mime_type}")
                continue
            before = file.size_bytes
            try:
                photos.normalise_stored(actor=None, file=file)
            except Exception as exc:  # one damaged file never stops the rest
                failed += 1
                self.stdout.write(f"FAIL  {file.pk}  {type(exc).__name__}")
                continue
            changed += 1
            self.stdout.write(f"DONE  {file.pk}  {before:>9} B -> {file.size_bytes} B")
        verb = "changed" if apply else "would change"
        self.stdout.write(
            f"normalise_photos: {verb} {changed}, already fine {fine}, skipped {skipped}, "
            f"failed {failed}" + ("" if apply else " (dry run: nothing was changed)")
        )
