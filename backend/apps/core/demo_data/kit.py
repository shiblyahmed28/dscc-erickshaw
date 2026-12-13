"""Shared pieces of the demo data set: the counts, invented identities, placeholder files, the
quiet mode and small steps used by several stages."""

import hashlib
import hmac
import io
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, fields
from datetime import date
from typing import Any

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone

from apps.core import files, pii
from apps.core.demo_data.numbers import demo_mobile
from apps.person import services as person_services
from apps.person.models import Person

EMAIL_DOMAIN = "demo.example"  # a reserved domain: nothing sent there is delivered


@dataclass(frozen=True)
class Counts:
    """How much of everything; ``--scale`` multiplies each number (at least one of each)."""

    owners: int = 40
    drivers: int = 40
    learners: int = 2
    failed_exams: int = 1
    makers: int = 5
    chassis: int = 80
    vehicles: int = 40
    garages: int = 10
    charging: int = 3
    cases_paid: int = 6
    cases_unpaid: int = 4
    accidents: int = 2

    @classmethod
    def scaled(cls, scale: float) -> Counts:
        values = {f.name: max(1, round(getattr(cls, f.name) * scale)) for f in fields(cls)}
        values["vehicles"] = min(values["vehicles"], values["owners"])
        values["garages"] = min(values["garages"], values["owners"])
        values["charging"] = min(values["charging"], values["garages"])
        values["chassis"] = max(values["chassis"], values["vehicles"] + values["makers"])
        return cls(**values)


# index blocks: one person per index, so a second run finds the same people
OWNERS, DRIVERS, MAKER_APPLICANTS, PENDING = 1000, 2000, 3000, 4000

_FIRST = (
    ("রফিকুল", "RAFIQUL", "MALE"), ("আব্দুল", "ABDUL", "MALE"), ("শফিকুল", "SHAFIQUL", "MALE"),
    ("মাহবুব", "MAHBUB", "MALE"), ("জাহাঙ্গীর", "JAHANGIR", "MALE"), ("কামরুল", "KAMRUL", "MALE"),
    ("সাইফুল", "SAIFUL", "MALE"), ("মিজান", "MIZAN", "MALE"), ("রেজাউল", "REZAUL", "MALE"),
    ("তারেক", "TAREQ", "MALE"), ("সোহেল", "SOHEL", "MALE"), ("বেলাল", "BELAL", "MALE"),
    ("নাসির", "NASIR", "MALE"), ("মাসুদ", "MASUD", "MALE"), ("রুবেল", "RUBEL", "MALE"),
    ("নূরজাহান", "NURJAHAN", "FEMALE"), ("সালমা", "SALMA", "FEMALE"),
)  # fmt: skip
_LAST = (
    ("ইসলাম", "ISLAM"), ("হোসেন", "HOSSAIN"), ("রহমান", "RAHMAN"), ("আলম", "ALAM"),
    ("আহমেদ", "AHMED"), ("করিম", "KARIM"), ("মিয়া", "MIA"), ("হক", "HAQUE"),
    ("উদ্দিন", "UDDIN"), ("সরকার", "SARKER"), ("খান", "KHAN"),
)  # fmt: skip
_ROADS = ("ধোলাইখাল রোড", "নবাবপুর রোড", "জনসন রোড", "দয়াগঞ্জ রোড", "লালবাগ রোড")


@dataclass(frozen=True)
class Identity:
    name_bn: str
    name_en: str
    gender: str
    nid: str
    mobile: str
    born: date
    father: str
    mother: str
    address: str


def identity(index: int) -> Identity:
    """The invented person of one index: always the same for the same index."""
    from apps.core.management.commands.seed_starter import starter_nid

    first_bn, first_en, gender = _FIRST[index % len(_FIRST)]
    last_bn, last_en = _LAST[(index * 7) % len(_LAST)]
    return Identity(
        name_bn=f"{first_bn} {last_bn}",
        name_en=f"{first_en} {last_en}",
        gender=gender,
        nid=starter_nid(10_000 + index),
        mobile=demo_mobile(index),
        born=date(1972 + index % 24, 1 + index % 12, 1 + (index * 3) % 27),
        father=f"আব্দুল {_LAST[(index + 3) % len(_LAST)][0]}",
        mother="রহিমা বেগম",
        address=f"{10 + index % 90}/{1 + index % 7} {_ROADS[index % len(_ROADS)]}, ঢাকা",
    )


def find_person(index: int) -> Person | None:
    return Person.objects.filter(nid_hash=pii.nid_hash(identity(index).nid)).first()


def person(actor: Any, index: int, **extra: Any) -> Person:
    found = find_person(index)
    if found is not None:
        return found
    who = identity(index)
    return person_services.create_person(
        actor=actor,
        name_bn=who.name_bn,
        name_en=who.name_en,
        father_name=who.father,
        mother_name=who.mother,
        date_of_birth=who.born,
        gender=who.gender,
        nid=who.nid,
        mobile=who.mobile,
        present_address=who.address,
        permanent_address="গ্রাম: শ্রীপুর, থানা: কালীগঞ্জ, জেলা: গাজীপুর",
        **extra,
    )


def placeholder(actor: Any, purpose: str, label: str, *, pdf: bool = False) -> Any:
    """A small picture or one-page PDF marked DEMO, made here and stored like any upload."""
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (800, 600), (232, 238, 244))  # above the photo size rule
    draw = ImageDraw.Draw(image)
    draw.rectangle((16, 16, 784, 584), outline=(60, 90, 120), width=4)
    draw.text((60, 280), f"DEMO - {label}", fill=(20, 40, 60))
    buffer = io.BytesIO()
    image.save(buffer, "PDF" if pdf else "PNG")
    name = f"demo-{label}.{'pdf' if pdf else 'png'}"
    return files.upload(
        actor=actor, uploaded_file=SimpleUploadedFile(name, buffer.getvalue()), purpose=purpose
    )


_SKIN = ((241, 194, 160), (224, 172, 128), (198, 134, 92), (161, 102, 66), (121, 78, 52))
_HAIR = ((20, 16, 14), (48, 33, 24), (86, 60, 40), (120, 120, 124), (12, 12, 20))
_BACKDROP = ((196, 214, 232), (214, 226, 204), (232, 218, 196), (208, 200, 226), (226, 206, 206))
_SHIRT = ((52, 96, 140), (96, 130, 78), (150, 92, 70), (88, 78, 130), (60, 60, 70))


def face_jpeg(index: int) -> bytes:
    """A small, invented cartoon face (3:4, about 25 KB), different for every ``index`` and never
    the picture of a real person: so the demo cards and licences show a photo in the box."""
    from PIL import Image, ImageDraw

    skin = _SKIN[index % 5]
    hair = _HAIR[(index // 5) % 5]
    image = Image.new("RGB", (600, 800), _BACKDROP[(index // 3) % 5])
    draw = ImageDraw.Draw(image)
    draw.ellipse((90, 560, 510, 1000), fill=_SHIRT[(index // 2) % 5])  # shoulders
    draw.rectangle((255, 470, 345, 600), fill=tuple(c - 18 for c in skin))  # neck
    draw.ellipse((150, 120 + (index % 3) * 6, 450, 530), fill=skin)  # head
    if index % 4 == 3:  # a cap
        draw.pieslice((140, 90, 460, 400), 180, 360, fill=hair)
        draw.rectangle((140, 244, 460, 262), fill=hair)
    else:
        draw.pieslice((140, 90, 460, 420), 180, 360, fill=hair)
    eye_y = 290 + (index % 2) * 6
    for x in (232, 368):
        draw.ellipse((x - 20, eye_y - 12, x + 20, eye_y + 12), fill=(250, 250, 250))
        draw.ellipse((x - 8, eye_y - 8, x + 8, eye_y + 8), fill=(30, 24, 20))
    draw.line((300, 310, 290, 372, 312, 376), fill=tuple(c - 40 for c in skin), width=5)  # nose
    mouth = 420 + (index % 3) * 4
    draw.arc((250, mouth - 24, 350, mouth + 24), 20, 160, fill=(120, 50, 50), width=6)
    if index % 3 == 1:  # a moustache
        draw.rectangle((256, 392, 344, 404), fill=hair)
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=85)
    return buffer.getvalue()


def face(actor: Any, purpose: str, index: int) -> Any:
    """The invented face of demo person ``index`` stored like an upload."""
    return files.upload(
        actor=actor,
        uploaded_file=SimpleUploadedFile(f"demo-face-{index}.jpg", face_jpeg(index)),
        purpose=purpose,
    )


def sale_code(chassis_no: str) -> str:
    """The same code for the same chassis on every run, so the demo sheet can list it again."""
    digest = hmac.new(
        settings.SECRET_KEY.encode(), f"demo-sale:{chassis_no}".encode(), hashlib.sha256
    ).digest()
    return f"{int.from_bytes(digest[:6], 'big') % 10**8:08d}"


@contextmanager
def quiet() -> Iterator[None]:
    """Seeding sends nothing to anybody: no notifications, e-mails, texts or Keycloak set-up
    mails, and the background tasks run here, so the records are complete when the command ends."""
    from apps.iam import keycloak_admin
    from apps.notify import subscribers
    from config.celery import app as celery_app

    eager = celery_app.conf.task_always_eager
    setup_mail = keycloak_admin.execute_actions_email
    celery_app.conf.task_always_eager = True
    keycloak_admin.execute_actions_email = lambda *args, **kwargs: None
    subscribers.unregister()
    trace = logging.getLogger("celery.app.trace")  # one line per task would bury the summary
    level = trace.level
    trace.setLevel(logging.WARNING)
    try:
        with override_settings(
            EMAIL_BACKEND="django.core.mail.backends.dummy.EmailBackend", SMS_PROVIDER="mock"
        ):
            yield
    finally:
        celery_app.conf.task_always_eager = eager
        keycloak_admin.execute_actions_email = setup_mail
        subscribers.register()
        trace.setLevel(level)


# ------------------------------------------------------------------ steps several stages share


def pay_unpaid(actor: Any, app: Any) -> None:
    """Pay what the application waits for (the mock channel)."""
    from apps.finance import invoices

    for invoice in app.invoices.filter(status="UNPAID").order_by("created_at"):
        invoices.mock_pay(actor=actor, invoice_id=invoice.pk)
    app.refresh_from_db()


def attach_required(actor: Any, app: Any) -> None:
    from apps.workflow import licence_apps, required_documents

    sections = (app.form_data or {}).get("sections") or {}
    wants_charging = (sections.get("request") or {}).get("wants_charging")
    wanted = [
        d.key
        for d in required_documents.documents_for(app.type, wants_charging=wants_charging)
        if d.required
    ]
    if wanted:
        licence_apps.attach_documents(
            actor=actor,
            application=app,
            documents={
                key: [
                    (
                        face(actor, "APPLICATION_DOC", sum(map(ord, str(app.pk)))).pk
                        if key == "photo"
                        else placeholder(actor, "APPLICATION_DOC", key, pdf=True).pk
                    )
                ]
                for key in wanted
            },
        )


def approve(actor: Any, app: Any, code: str) -> None:
    """Approve the open task of one stage (documents are checked first)."""
    from apps.workflow import approvals
    from apps.workflow.models import ApprovalTask

    for document in app.documents.exclude(status="VERIFIED"):
        approvals.verify_document(
            actor=actor, application=app, document=document, status="VERIFIED"
        )
    task = (
        ApprovalTask.objects.filter(application=app, status="PENDING", step__code=code)
        .select_related("step")
        .first()
    )
    if task is None:
        raise RuntimeError(f"{app.application_no}: no open {code} task (state {app.state})")
    approvals.approve(actor=actor, task=task, comment="demo data")
    app.refresh_from_db()


def passing_answers(actor: Any, run: Any) -> list[dict[str, Any]]:
    from apps.licensing import checklists

    out: list[dict[str, Any]] = []
    for key, item in checklists.items_of(run.template).items():
        entry: dict[str, Any] = {"item": key}
        if item.item_type == "YES_NO":
            entry["yes"] = True
        elif item.item_type == "SCORE":
            entry["number"] = str(item.max_score)
        elif item.item_type == "NUMBER":
            low, high = checklists.limits_of(item, timezone.localdate())
            value = item.target_value if item.target_value is not None else low
            entry["number"] = str(value if value is not None else high)
        else:
            entry["text"] = "ঠিক আছে"
        if item.photo_required:
            entry["photo"] = placeholder(actor, "CHECKLIST_PHOTO", "checklist").pk
        out.append(entry)
    return out


def run_checklist(actor: Any, app: Any, kind: str, appointment: Any = None) -> Any:
    from apps.licensing import checklists

    run = checklists.start_run(actor=actor, application=app, kind=kind, appointment=appointment)
    checklists.save_answers(actor=actor, run=run, answers=passing_answers(actor, run))
    return checklists.sign(actor=actor, run=run)
