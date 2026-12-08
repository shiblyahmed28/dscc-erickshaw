"""Make the stored licence PDFs and current Blue Books again, after a layout change (ADR-X89).
The old files stay in the file store. Safe to repeat."""

from typing import Any

from django.core.management.base import BaseCommand

from apps.fleet import documents as fleet_documents
from apps.fleet.models import BlueBook
from apps.licensing import pdf_service
from apps.licensing.models import Licence


class Command(BaseCommand):
    help = "Render the stored licence PDFs and the current Blue Books again."

    def handle(self, *args: Any, **options: Any) -> None:
        made, failed = {"licences": 0, "blue books": 0}, 0
        jobs: list[tuple[str, Any]] = [
            ("licences", lambda pk=pk: pdf_service.make_pdf(licence_id=pk, actor=None))
            for pk in Licence.objects.filter(pdf_file__isnull=False).values_list("pk", flat=True)
        ]
        jobs += [
            ("blue books", lambda b=b: fleet_documents.refresh_blue_book(b.registration))
            for b in BlueBook.objects.filter(superseded_by__isnull=True).select_related(
                "registration"
            )
        ]
        for kind, job in jobs:
            try:
                job()
                made[kind] += 1
            except Exception as exc:  # one broken record must not stop the others
                failed += 1
                self.stderr.write(f"{kind}: {exc!r}")
        self.stdout.write(f"remake_pdfs: {made}, failed {failed}")
