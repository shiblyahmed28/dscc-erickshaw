"""X3.3: the appointment and checklist API: permissions, scope, assignment, photos."""

from datetime import timedelta
from typing import Any

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core import files as core_files
from apps.iam.enums import ScopeType
from apps.licensing import appointments, checklists

from .test_x33_appointments import make_app
from .test_x33_checklists import answers_for, picture

pytestmark = pytest.mark.django_db
BASE = "/api/v1/licensing/"


def client(user: Any) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def staff(django_user_model, grant):
    def make(name: str, *codes: str, **scope: Any):
        user = django_user_model.objects.create_user(f"{name}@dscc.local", "pw", user_type="STAFF")
        if codes:
            grant(user, *codes, **scope)
        return user

    return make


@pytest.fixture
def officer(staff):
    return staff(
        "full",
        "page.appointments",
        "appointment.schedule",
        "appointment.manage_places",
        "page.checklists",
        "checklist.fill",
        "checklist.manage_templates",
    )


def tomorrow() -> str:
    return str(timezone.localdate() + timedelta(days=1))


def test_places_slots_and_an_appointment_over_http(officer):
    c = client(officer)
    place = c.post(
        BASE + "appointment-places/",
        {"name_bn": "কেন্দ্র", "name_en": "Centre", "purposes": ["SITE_VISIT"]},
        format="json",
    )
    assert place.status_code == 201, place.content
    bulk = c.post(
        BASE + "appointment-slots/bulk/",
        {
            "place": place.json()["id"],
            "date_from": tomorrow(),
            "date_to": str(timezone.localdate() + timedelta(days=7)),
            "weekdays": [0, 1, 2, 3, 4, 5, 6],
            "times": [{"start": "10:00", "end": "11:00"}],
            "capacity": 2,
            "skip_holidays": False,
        },
        format="json",
    )
    assert bulk.status_code == 201 and bulk.json()["created"] == 7, bulk.content
    slots = c.get(BASE + "appointment-slots/?open=1&purpose=SITE_VISIT").json()["results"]
    app = make_app(officer)
    made = c.post(
        BASE + "appointments/",
        {"application": str(app.pk), "purpose": "SITE_VISIT", "slot": slots[0]["id"]},
        format="json",
    )
    assert made.status_code == 201, made.content
    appt = made.json()
    assert appt["application"]["application_no"] == app.application_no
    assert appt["history"][0]["action"] == "SCHEDULED"
    moved = c.post(
        f"{BASE}appointments/{appt['id']}/reschedule/", {"slot": slots[1]["id"]}, format="json"
    )
    assert moved.status_code == 200 and moved.json()["reschedule_count"] == 1
    assert len(c.get(f"{BASE}appointments/?application={app.pk}").json()["results"]) == 1
    assert c.get(BASE + "appointments/?from=nonsense").status_code == 400
    assert c.get(BASE + "appointment-slots/?place=abc").status_code == 400
    gone = c.post(f"{BASE}appointments/{appt['id']}/cancel/", {"reason": "x"}, format="json")
    assert gone.status_code == 200 and gone.json()["status"] == "CANCELLED"


def test_each_action_needs_its_own_permission(staff, officer):
    viewer = staff("viewer", "page.appointments", "page.checklists")
    c = client(viewer)
    app = make_app(officer)
    for url, body in (
        ("appointment-places/", {"name_bn": "ক", "name_en": "A", "purposes": ["DL_EXAM"]}),
        (
            "appointments/",
            {"application": str(app.pk), "purpose": "SITE_VISIT", "date": tomorrow()},
        ),
        ("checklist-runs/", {"application": str(app.pk), "kind": "GARAGE_SITE"}),
        ("checklist-templates/", {"kind": "GARAGE_SITE"}),
    ):
        assert c.post(BASE + url, body, format="json").status_code == 403, url
    nobody = staff("nobody")
    for url in ("appointments/", "appointment-places/", "checklist-runs/", "checklist-templates/"):
        assert client(nobody).get(BASE + url).status_code == 403, url


def test_places_and_templates_are_city_wide_masters(staff):
    from apps.fleet.tests.factories import make_ward, make_zone

    zone = make_zone("Z81")
    ward = make_ward(71, zone)
    scoped = staff(
        "zonal",
        "appointment.manage_places",
        "checklist.manage_templates",
        scope_type=ScopeType.WARD,
        scope_ids=[ward.pk],
    )
    c = client(scoped)
    body = {"name_bn": "ক", "name_en": "A", "purposes": ["DL_EXAM"]}
    assert c.post(BASE + "appointment-places/", body, format="json").status_code == 403
    publish = {"kind": "DL_EXAM", "name_bn": "ক", "name_en": "A", "sections": [{}]}
    assert c.post(BASE + "checklist-templates/", publish, format="json").status_code == 403


def test_a_zone_scoped_officer_reaches_only_what_is_assigned(staff, officer):
    from apps.fleet.tests.factories import make_zone

    zone = make_zone("Z82")
    scoped = staff(
        "zone82",
        "page.appointments",
        "appointment.schedule",
        "page.checklists",
        "checklist.fill",
        scope_type=ScopeType.OP_ZONE,
        scope_ids=[zone.pk],
    )
    call_command("seed_checklist_templates", verbosity=0)
    app = make_app(officer)  # a licence application has no zone
    appt = appointments.schedule(
        actor=officer, application=app, purpose="SITE_VISIT", day=timezone.localdate()
    )
    c = client(scoped)
    assert c.get(BASE + "appointments/").json()["results"] == []
    assert c.get(f"{BASE}appointments/{appt.pk}/").status_code == 404
    start = {"application": str(app.pk), "kind": "GARAGE_SITE"}
    assert c.post(BASE + "checklist-runs/", start, format="json").status_code == 404
    assert c.get(f"{BASE}applications/{app.pk}/options/").status_code == 404
    appt.officers.set([scoped])  # assigned to the visit
    assert [a["id"] for a in c.get(BASE + "appointments/?mine=1").json()["results"]] == [
        str(appt.pk)
    ]
    assert c.post(BASE + "checklist-runs/", start, format="json").status_code == 201
    options = c.get(f"{BASE}applications/{app.pk}/options/").json()
    assert options["purposes"] == ["SITE_VISIT"]
    assert options["checklist_kinds"] == ["GARAGE_SITE", "CHARGING_SITE"]


def test_a_manufacturer_user_sees_no_appointments(officer, django_user_model):
    from apps.iam.models import Permission, Role, RolePermission, UserRole
    from apps.iam.services import organisations

    appointments.schedule(
        actor=officer,
        application=make_app(officer),
        purpose="SITE_VISIT",
        day=timezone.localdate(),
    )
    org = organisations.create_manufacturer_organisation(
        actor=officer, code="X33M", name_bn="ক", name_en="Maker"
    )
    user = django_user_model.objects.create_user(
        "m@mfr.local", "pw", user_type="STAFF", organisation=org
    )
    role = Role.objects.create(
        code="mfr_appts", name_bn="প", name_en="P", organisation_kind="MANUFACTURER"
    )
    perm, _ = Permission.objects.get_or_create(
        code="page.appointments",
        defaults={"module": "licensing", "kind": "PAGE", "name_bn": "অ", "name_en": "A"},
    )
    RolePermission.objects.create(role=role, permission=perm)
    UserRole.objects.create(user=user, role=role)
    assert client(user).get(BASE + "appointments/").json()["results"] == []


def test_a_citizen_reaches_none_of_it(django_user_model, officer):
    citizen = django_user_model.objects.create_user("c@example.com", None, user_type="CITIZEN")
    for url in ("appointments/", "appointment-slots/", "checklist-runs/", "checklist-templates/"):
        assert client(citizen).get(BASE + url).status_code == 403, url


def test_fill_sign_and_print_over_http(officer, monkeypatch):
    from apps.core import storage

    monkeypatch.setattr(
        storage, "presign_get", lambda key, name, **kw: ("https://files/c", timezone.now())
    )
    call_command("seed_checklist_templates", verbosity=0)
    c = client(officer)
    app = make_app(officer)
    run = c.post(
        BASE + "checklist-runs/",
        {"application": str(app.pk), "kind": "GARAGE_SITE"},
        format="json",
    ).json()
    assert run["status"] == "DRAFT" and "premises.address_matches" in run["missing"]
    assert run["limits"]["premises.capacity"] == {"min": "1.00", "max": None}
    assert c.get(f"{BASE}checklist-runs/{run['id']}/pdf/").json()["code"] == "CHECKLIST_NOT_SIGNED"
    model = checklists.ChecklistRun.objects.get(pk=run["id"])
    body = {
        "answers": [
            {**e, "photo": str(e["photo"]) if e.get("photo") else None}
            for e in answers_for(model, officer)
        ]
    }
    saved = c.put(f"{BASE}checklist-runs/{run['id']}/answers/", body, format="json")
    assert saved.status_code == 200 and saved.json()["missing"] == [], saved.content
    signed = c.post(f"{BASE}checklist-runs/{run['id']}/sign/")
    assert signed.status_code == 200 and signed.json()["result"] == "PASS", signed.content
    assert signed.json()["answers"]["premises.address_matches"]["passed"] is True
    pdf = c.get(f"{BASE}checklist-runs/{run['id']}/pdf/")
    assert pdf.status_code == 200 and pdf.json()["url"] == "https://files/c"
    listed = c.get(f"{BASE}checklist-runs/?application={app.pk}").json()["results"]
    assert [r["result"] for r in listed] == ["PASS"]


def test_a_checklist_picture_is_read_only_by_who_may_see_the_run(officer, staff):
    call_command("seed_checklist_templates", verbosity=0)
    run = checklists.start_run(actor=officer, application=make_app(officer), kind="GARAGE_SITE")
    photo = picture(officer, 7)
    checklists.save_answers(
        actor=officer, run=run, answers=[{"item": "premises.site_photo", "photo": photo.pk}]
    )
    assert core_files.can_access(staff("reader", "page.checklists"), photo)
    # general document rights do not open it, and a picture on no run is its uploader's alone
    assert not core_files.can_access(staff("other", "document.view", "page.applications"), photo)
    loose = picture(officer, 8)
    assert not core_files.can_access(staff("reader2", "page.checklists"), loose)


def test_publishing_over_http(officer):
    c = client(officer)
    body = {
        "kind": "GARAGE_SITE",
        "name_bn": "ক",
        "name_en": "A",
        "sections": [
            {
                "code": "s",
                "name_bn": "অ",
                "name_en": "S",
                "items": [{"code": "i", "name_bn": "প", "name_en": "Q", "item_type": "YES_NO"}],
            }
        ],
    }
    first = c.post(BASE + "checklist-templates/", body, format="json")
    assert first.status_code == 201 and first.json()["version"] == 1, first.content
    assert c.post(BASE + "checklist-templates/", body, format="json").json()["version"] == 2
    current = c.get(BASE + "checklist-templates/?current=1&kind=GARAGE_SITE").json()["results"]
    assert [t["version"] for t in current] == [2]
    bad = c.post(BASE + "checklist-templates/", {**body, "sections": [{}]}, format="json")
    assert bad.status_code == 422 and bad.json()["code"] == "CHECKLIST_TEMPLATE_INVALID"


# ------------------------------------------------------------------ review fixes (X3.3 ★)


def test_a_run_and_its_picture_are_closed_to_an_unassigned_zone_holder(officer, staff):
    from apps.fleet.tests.factories import make_zone

    call_command("seed_checklist_templates", verbosity=0)
    run = checklists.start_run(actor=officer, application=make_app(officer), kind="GARAGE_SITE")
    photo = picture(officer, 31)
    checklists.save_answers(
        actor=officer, run=run, answers=[{"item": "premises.site_photo", "photo": photo.pk}]
    )
    scoped = staff(
        "zone83",
        "page.checklists",
        "checklist.fill",
        scope_type=ScopeType.OP_ZONE,
        scope_ids=[make_zone("Z83").pk],
    )
    assert not core_files.can_access(scoped, photo)
    c = client(scoped)
    base = f"{BASE}checklist-runs/{run.pk}/"
    assert c.get(base).status_code == 404
    assert c.put(base + "answers/", {"answers": []}, format="json").status_code == 404
    assert c.post(base + "sign/").status_code == 404
    assert c.get(base + "pdf/").status_code == 404


def test_a_cancelled_assignment_opens_nothing(officer, staff):
    from apps.fleet.tests.factories import make_zone

    call_command("seed_checklist_templates", verbosity=0)
    scoped = staff(
        "zone84",
        "page.appointments",
        "page.checklists",
        "checklist.fill",
        scope_type=ScopeType.OP_ZONE,
        scope_ids=[make_zone("Z84").pk],
    )
    app = make_app(officer)
    appt = appointments.schedule(
        actor=officer, application=app, purpose="SITE_VISIT", day=timezone.localdate()
    )
    appt.officers.set([scoped])
    run = checklists.start_run(actor=officer, application=app, kind="GARAGE_SITE")
    c = client(scoped)
    assert c.get(f"{BASE}checklist-runs/{run.pk}/").status_code == 200
    appointments.cancel(actor=officer, appointment=appt, reason="reassigned")
    assert c.get(f"{BASE}checklist-runs/{run.pk}/").status_code == 404
    assert c.get(f"{BASE}applications/{app.pk}/options/").status_code == 404
    start = {"application": str(app.pk), "kind": "CHARGING_SITE"}
    assert c.post(BASE + "checklist-runs/", start, format="json").status_code == 404
    # their own cancelled appointment stays visible to them
    assert [a["id"] for a in c.get(BASE + "appointments/?mine=1").json()["results"]] == [
        str(appt.pk)
    ]


# ------------------------------------------------------------------ independent review


def test_a_closed_slot_can_be_opened_again(officer, staff):
    from apps.core.models import AuditLog
    from apps.licensing.models import AppointmentSlot

    c = client(officer)
    place = appointments.save_place(
        actor=officer, name_bn="কেন্দ্র", name_en="Centre", purposes=["SITE_VISIT"]
    )
    body = {
        "place": str(place.pk),
        "date_from": tomorrow(),
        "date_to": tomorrow(),
        "weekdays": [0, 1, 2, 3, 4, 5, 6],
        "times": [{"start": "10:00", "end": "11:00"}],
        "capacity": 1,
        "skip_holidays": False,
    }
    assert c.post(BASE + "appointment-slots/bulk/", body, format="json").status_code == 201
    slot = AppointmentSlot.objects.get(place=place)
    assert c.post(f"{BASE}appointment-slots/{slot.pk}/close/").json()["is_open"] is False
    # publishing the same time again leaves it closed: reopening is its own act
    assert c.post(BASE + "appointment-slots/bulk/", body, format="json").json()["created"] == 0
    viewer = client(staff("slotviewer", "page.appointments"))
    assert viewer.post(f"{BASE}appointment-slots/{slot.pk}/reopen/").status_code == 403
    opened = c.post(f"{BASE}appointment-slots/{slot.pk}/reopen/")
    assert opened.status_code == 200 and opened.json()["is_open"] is True, opened.content
    assert AuditLog.objects.filter(
        entity="licensing.appointment_slot", entity_id=str(slot.pk), after__is_open=True
    ).exists()
    listed = c.get(BASE + "appointment-slots/?open=1").json()["results"]
    assert [s["id"] for s in listed] == [str(slot.pk)]


def test_an_assigned_officer_may_leave_the_appointment_while_moving_it(staff, officer):
    from apps.fleet.tests.factories import make_zone

    zone = make_zone("Z83")
    scoped = staff(
        "zone83",
        "page.appointments",
        "appointment.schedule",
        scope_type=ScopeType.OP_ZONE,
        scope_ids=[zone.pk],
    )
    appt = appointments.schedule(
        actor=officer,
        application=make_app(officer),
        purpose="SITE_VISIT",
        day=timezone.localdate() + timedelta(days=1),
    )
    appt.officers.set([scoped])  # their only way to this application
    moved = client(scoped).post(
        f"{BASE}appointments/{appt.pk}/reschedule/", {"officers": []}, format="json"
    )
    assert moved.status_code == 200, moved.content
    assert moved.json()["officers"] == []
    assert client(scoped).get(f"{BASE}appointments/{appt.pk}/").status_code == 404


def test_a_place_takes_an_english_address_and_a_ward_and_can_be_edited(officer):
    from apps.fleet.tests.factories import make_ward, make_zone

    ward = make_ward(72, make_zone("Z84"))
    c = client(officer)
    made = c.post(
        BASE + "appointment-places/",
        {"name_bn": "কেন্দ্র", "name_en": "Centr", "purposes": ["DL_EXAM"]},
        format="json",
    ).json()
    edited = c.patch(
        f"{BASE}appointment-places/{made['id']}/",
        {"name_en": "Centre", "address_en": "27 Road", "ward": str(ward.pk)},
        format="json",
    )
    assert edited.status_code == 200, edited.content
    assert edited.json()["name_en"] == "Centre" and edited.json()["address_en"] == "27 Road"
    assert edited.json()["ward"] == str(ward.pk)


def test_a_date_that_does_not_exist_is_a_400(officer):
    c = client(officer)
    for url in ("appointments/?from=2026-02-30", "appointment-slots/?to=2026-13-01"):
        assert c.get(BASE + url).status_code == 400, url
