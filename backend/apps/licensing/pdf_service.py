"""Make and store a licence's PDF (X3.1). The row is locked while the new file is linked, so two
runs never leave an older PDF linked after a newer one."""

from typing import Any

from django.db import transaction

from apps.core import audit
from apps.core.enums import AuditAction

from . import documents
from .enums import LicenceEventType
from .models import Licence, LicenceEvent


def make_pdf(*, licence_id: Any, actor: Any) -> Any:
    with transaction.atomic():
        licence = (
            Licence.objects.select_for_update(of=("self",))
            .select_related("holder_person", "organisation", "ward", "parent", "issued_by")
            .filter(pk=licence_id)
            .first()
        )
        if licence is None:
            return None
        file = documents.render(licence, actor=actor)
        previous = licence.pdf_file_id
        licence.pdf_file = file
        licence.save(update_fields=["pdf_file", "updated_at"])
        LicenceEvent.objects.create(
            licence=licence,
            type=LicenceEventType.PDF_MADE,
            actor=actor if getattr(actor, "pk", None) else None,
            data={"file": str(file.pk), "status": licence.status},
        )
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="licensing.licence",
            entity_id=licence.pk,
            before={"pdf_file": str(previous) if previous else None},
            after={"pdf_file": str(file.pk)},
        )
    return file


def make_checklist_pdf(*, run_id: Any, actor: Any) -> Any:
    """(Re)make a signed checklist run's PDF (X3.3)."""
    from . import checklist_documents
    from .enums import ChecklistRunStatus
    from .models import ChecklistRun

    with transaction.atomic():
        run = (
            ChecklistRun.objects.select_for_update(of=("self",))
            .select_related("template", "application__applicant_person", "filled_by")
            .filter(pk=run_id, status=ChecklistRunStatus.SIGNED)
            .first()
        )
        if run is None:
            return None
        file = checklist_documents.render(run, actor=actor)
        previous = run.pdf_file_id
        run.pdf_file = file
        run.save(update_fields=["pdf_file", "updated_at"])
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="licensing.checklist_run",
            entity_id=run.pk,
            before={"pdf_file": str(previous) if previous else None},
            after={"pdf_file": str(file.pk)},
        )
    return file
