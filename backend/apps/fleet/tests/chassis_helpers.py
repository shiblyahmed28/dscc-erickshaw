"""What X5.4 asks of a manufacturer's chassis in tests: a licensed model, the part serials and the
plate photo."""

import io
from typing import Any

from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.core import files
from apps.core.enums import FilePurpose
from apps.fleet import submissions
from apps.fleet.models import ApprovedModel, ChassisMaster, Manufacturer
from apps.licensing import services as licensing
from apps.licensing.enums import LicenceKind
from apps.licensing.models import Licence


def jpeg(colour: tuple[int, int, int] = (10, 120, 30)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), colour).save(buf, "JPEG")
    return buf.getvalue()


def licence_model(
    actor: Any, maker: Manufacturer, model: ApprovedModel, quota: int = 100
) -> Licence:
    """The MODEL licence a model-approval application would have issued."""
    parent = Licence.objects.get(
        kind=LicenceKind.MANUFACTURER, organisation_id=maker.organisation_id
    )
    return licensing.issue(
        actor=actor,
        kind=LicenceKind.MODEL,
        holder_person=parent.holder_person,
        organisation=parent.organisation,
        subject=model,
        parent=parent,
        quota_total=quota,
    )


def plate_photo(user: Any) -> Any:
    stored = files.upload(
        actor=user,
        uploaded_file=SimpleUploadedFile("plate.jpg", jpeg()),
        purpose=FilePurpose.VEHICLE_PHOTO,
        app="fleet",
    )
    return stored.pk


def components(user: Any, n: str, model: str = "Rider", **over: Any) -> dict[str, Any]:
    """The arguments of ``submissions.add_chassis`` beyond the maker and the chassis number."""
    out: dict[str, Any] = {
        "actor": user,
        "motor_no": f"MT-{n}",
        "model": model,
        "controller_no": f"CT-{n}",
        "speedometer_no": f"SP-{n}",
        "battery": {"serial_no": f"B-{n}"},
        "plate_photo": plate_photo(user),
    }
    out.update(over)
    return out


def add(user: Any, maker: Manufacturer, n: str, model: str = "Rider", **over: Any) -> ChassisMaster:
    return submissions.add_chassis(
        maker=maker, chassis_no=f"CH-{n}", **components(user, n, model, **over)
    )
