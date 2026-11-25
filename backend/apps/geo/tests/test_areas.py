"""R1.2: areas: services (save, text box, import, rollback, unlisted) and the API."""

import io

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from openpyxl import Workbook, load_workbook
from rest_framework.test import APIClient

from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.models import AuditLog
from apps.geo import area_services as svc
from apps.geo.enums import AreaSource, ImportBatchStatus, UnlistedStatus
from apps.geo.models import Area, AreaImportBatch, OpZone, UnlistedArea, Ward
from apps.iam.enums import ScopeType

pytestmark = pytest.mark.django_db
G = "/api/v1/geo/"


def api(user=None) -> APIClient:
    client = APIClient()
    if user is not None:
        client.force_authenticate(user)
    return client


@pytest.fixture
def manager(django_user_model, grant, seeded):
    user = django_user_model.objects.create_user(
        "am@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(user, "page.settings", "geo.area_manage")
    return user


@pytest.fixture
def ward(seeded):
    return Ward.objects.get(number=15)  # Purple by default


def xlsx(rows, header=("ward_no", "name_en", "name_bn", "colour_zone", "aliases")) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.append(list(header))
    for r in rows:
        ws.append(list(r))
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ------------------------------------------------------------------ single area


def test_save_area_creates_normalises_and_audits(manager, ward):
    a = svc.save_area(
        actor=manager,
        instance=None,
        data={
            "ward_id": ward.pk,
            "name_en": "  Dhanmondi   R/A ",
            "name_bn": "ধানমন্ডি",
            "aliases": ["Dhanmondi", " Dhanmondi ", "ধানমন্ডি আবাসিক", ""],
        },
    )
    assert (a.name_en, a.aliases, a.source, a.is_active) == (
        "Dhanmondi R/A",
        ["Dhanmondi", "ধানমন্ডি আবাসিক"],
        "MANUAL",
        True,
    )
    assert a.search_text == "dhanmondira ধানমন্ডি dhanmondi ধানমন্ডিআবাসিক"
    log = AuditLog.objects.get(entity="geo.area", entity_id=a.pk)
    assert log.action == "CREATE" and log.actor_user_id == manager.pk


def test_an_area_needs_a_name_and_names_are_unique_inside_a_ward_only(manager, ward):
    with pytest.raises(BusinessRuleError) as e:
        svc.save_area(actor=manager, instance=None, data={"ward_id": ward.pk, "name_en": " "})
    assert e.value.code == "AREA_NAME_REQUIRED"
    svc.save_area(actor=manager, instance=None, data={"ward_id": ward.pk, "name_en": "Azimpur"})
    with pytest.raises(ConflictError) as dup:
        svc.save_area(actor=manager, instance=None, data={"ward_id": ward.pk, "name_en": "AZIMPUR"})
    assert dup.value.code == "AREA_EXISTS"
    other = Ward.objects.get(number=16)  # same name in another ward is fine
    svc.save_area(actor=manager, instance=None, data={"ward_id": other.pk, "name_en": "Azimpur"})
    with pytest.raises(ConflictError):  # Bangla-only names are unique too
        for _ in range(2):
            svc.save_area(
                actor=manager, instance=None, data={"ward_id": ward.pk, "name_bn": "আজিম"}
            )


def test_an_area_cannot_move_to_another_ward(manager, ward):
    a = svc.save_area(actor=manager, instance=None, data={"ward_id": ward.pk, "name_en": "X Area"})
    with pytest.raises(BusinessRuleError):
        svc.save_area(actor=manager, instance=a, data={"ward_id": Ward.objects.get(number=1).pk})
    with pytest.raises(BusinessRuleError):
        svc.save_area(actor=manager, instance=a, data={"unknown": 1})


def test_zone_override_sets_the_effective_zone_and_the_default_zone_clears_it(manager, ward):
    green = OpZone.objects.get(colour_name_en="Green")
    a = svc.save_area(actor=manager, instance=None, data={"ward_id": ward.pk, "name_en": "Edge"})
    row = svc.areas_qs().get(pk=a.pk)
    assert row.effective_op_zone_id == ward.op_zone_id and row.op_zone_override_id is None
    svc.save_area(actor=manager, instance=a, data={"op_zone_override_id": green.pk})
    row = svc.areas_qs().get(pk=a.pk)
    assert row.effective_op_zone_id == green.pk and row.effective_op_zone_code == "Z2"
    assert AuditLog.objects.filter(entity="geo.area", entity_id=a.pk).count() == 2
    svc.save_area(actor=manager, instance=a, data={"op_zone_override_id": ward.op_zone_id})
    assert svc.areas_qs().get(pk=a.pk).op_zone_override_id is None  # same as default: no override
    with pytest.raises(BusinessRuleError) as e:
        svc.save_area(actor=manager, instance=a, data={"op_zone_override_id": ward.pk})
    assert e.value.code == "ZONE_NOT_FOUND"


def test_the_effective_zone_follows_the_ward_when_the_ward_moves(manager, ward):
    a = svc.save_area(actor=manager, instance=None, data={"ward_id": ward.pk, "name_en": "Follow"})
    blue = OpZone.objects.get(colour_name_en="Blue")
    Ward.objects.filter(pk=ward.pk).update(op_zone=blue)
    assert svc.areas_qs().get(pk=a.pk).effective_op_zone_id == blue.pk


# ------------------------------------------------------------------ the text box


def test_text_box_preview_changes_nothing_and_apply_does_everything_with_audit(manager, ward):
    svc.apply_ward_text(actor=manager, ward=ward, text="Azimpur\nLalbagh | লালবাগ\nOld Place")
    assert Area.objects.filter(ward=ward, is_active=True).count() == 3
    text = "Azimpur | আজিমপুর\nLalbagh | লালবাগ\nNew Area"
    plan = svc.preview_ward_text(ward=ward, text=text)
    assert [r["name_en"] for r in plan.added] == ["New Area"]
    assert plan.renamed == [
        {"from_en": "Azimpur", "from_bn": "", "name_en": "Azimpur", "name_bn": "আজিমপুর"}
    ]
    assert [r["name_en"] for r in plan.deactivated] == ["Old Place"] and plan.unchanged == 1
    assert Area.objects.filter(ward=ward).count() == 3  # preview wrote nothing
    before = AuditLog.objects.filter(entity="geo.area").count()
    svc.apply_ward_text(actor=manager, ward=ward, text=text)
    assert AuditLog.objects.filter(entity="geo.area").count() == before + 3
    old = Area.objects.get(ward=ward, name_en="Old Place")
    assert old.is_active is False  # kept for history
    assert Area.objects.get(ward=ward, name_en="Azimpur").name_bn == "আজিমপুর"
    assert svc.ward_text(ward).splitlines() == [
        "Azimpur | আজিমপুর",
        "Lalbagh | লালবাগ",
        "New Area",
    ]
    svc.apply_ward_text(actor=manager, ward=ward, text="Old Place")  # typed again: re-activated
    assert Area.objects.get(pk=old.pk).is_active is True
    assert Area.objects.filter(ward=ward, name_en="Old Place").count() == 1


def test_a_deactivated_area_in_use_stays_but_is_hidden_from_search(manager, ward):
    a = svc.save_area(actor=manager, instance=None, data={"ward_id": ward.pk, "name_en": "Hidden"})
    unlisted = UnlistedArea.objects.create(ward=ward, text="Hidden", area=a)
    svc.apply_ward_text(actor=manager, ward=ward, text="Other One")
    assert Area.objects.filter(pk=a.pk, is_active=False).exists()
    unlisted.refresh_from_db()
    assert unlisted.area_id == a.pk  # history intact
    assert svc.search_areas("hidden") == []
    assert [x.pk for x in svc.search_areas("hidden", include_inactive=True)] == [a.pk]


# ------------------------------------------------------------------ search


def test_search_ranks_exact_then_prefix_then_contains_and_ignores_digits_and_spaces(manager, ward):
    for name in ("Motijheel Colony", "Motijheel", "Old Motijheel", "Block 2", "Mohakhali"):
        svc.save_area(actor=manager, instance=None, data={"ward_id": ward.pk, "name_en": name})
    svc.save_area(
        actor=manager,
        instance=None,
        data={
            "ward_id": ward.pk,
            "name_en": "Hatirjheel",
            "name_bn": "হাতিরঝিল",
            "aliases": ["Hatir Jheel"],
        },
    )
    names = [a.name_en for a in svc.search_areas("motijheel")]
    assert names == ["Motijheel", "Motijheel Colony", "Old Motijheel"]
    assert next(a.name_en for a in svc.search_areas("MOTI jheel")) == "Motijheel"
    assert [a.name_en for a in svc.search_areas("block২")] == ["Block 2"]
    assert [a.name_en for a in svc.search_areas("হাতিরঝিল")] == ["Hatirjheel"]
    assert [a.name_en for a in svc.search_areas("hatir jheel")] == ["Hatirjheel"]  # alias
    assert svc.search_areas("zzzz") == []


def test_search_is_limited_to_20_and_can_filter_by_ward_and_effective_zone(manager, ward):
    for i in range(25):
        svc.save_area(
            actor=manager, instance=None, data={"ward_id": ward.pk, "name_en": f"Alpha {i}"}
        )
    assert len(svc.search_areas("alpha")) == 20
    other = Ward.objects.get(number=1)
    svc.save_area(actor=manager, instance=None, data={"ward_id": other.pk, "name_en": "Alpha Far"})
    assert [a.name_en for a in svc.search_areas("alpha", ward=other.pk)] == ["Alpha Far"]
    green = OpZone.objects.get(colour_name_en="Green")  # ward 1 is Green by default
    assert [a.name_en for a in svc.search_areas("alpha", zone=green.pk)] == ["Alpha Far"]
    a = Area.objects.get(name_en="Alpha 3")
    svc.save_area(actor=manager, instance=a, data={"op_zone_override_id": green.pk})
    assert {x.name_en for x in svc.search_areas("alpha", zone=green.pk)} == {"Alpha Far", "Alpha 3"}


# ------------------------------------------------------------------ import and rollback


def test_import_dry_run_reports_counts_and_row_errors_and_writes_nothing(manager, seeded):
    data = xlsx(
        [
            (15, "Dhanmondi", "ধানমন্ডি", "", "Dhanmondi R/A; Dhan"),
            (16, "Kalabagan", "", "Green", ""),
            (99, "Nowhere", "", "", ""),
            (15, "", "", "", ""),
            (15, "Bad Zone", "", "Pink", ""),
            (15, "dhanmondi", "", "", ""),
        ]
    )
    rep = svc.import_areas(actor=manager, file_name="a.xlsx", content=data, dry_run=True)
    assert (rep.rows, rep.create, rep.update) == (6, 2, 0)
    assert [(e["row"], e["problems"][0][:12]) for e in rep.errors] == [
        (4, "ward_no must"),
        (5, "name_en or n"),
        (6, "unknown colo"),
        (7, "repeated in "),
    ]
    assert Area.objects.count() == 0 and AreaImportBatch.objects.count() == 0


def test_import_with_errors_applies_nothing(manager, seeded):
    data = xlsx([(15, "Good", "", "", ""), (99, "Bad", "", "", "")])
    with pytest.raises(BusinessRuleError) as e:
        svc.import_areas(actor=manager, file_name="a.xlsx", content=data, dry_run=False)
    assert e.value.code == "AREA_IMPORT_ERRORS" and Area.objects.count() == 0


def test_import_skip_errors_applies_only_the_valid_rows(manager, seeded):
    data = xlsx([(15, "Good", "", "", ""), (99, "Bad", "", "", "")])
    rep = svc.import_areas(
        actor=manager, file_name="a.xlsx", content=data, dry_run=False, skip_errors=True
    )
    assert (rep.rows, rep.create, len(rep.errors)) == (2, 1, 1)
    assert list(Area.objects.values_list("name_en", flat=True)) == ["Good"]


def test_import_areas_command_dry_run_then_apply_reports_counts(seeded, tmp_path):
    path = tmp_path / "areas.xlsx"
    path.write_bytes(
        xlsx([(15, "One", "", "", ""), (16, "Two", "", "", ""), (99, "Bad", "", "", "")])
    )
    out = io.StringIO()
    call_command("import_areas", file=path, dry_run=True, stdout=out)
    assert "dry run): rows=3 create=2 update=0 errors=1" in out.getvalue()
    assert Area.objects.count() == 0
    with pytest.raises(CommandError):
        call_command("import_areas", file=path, stdout=io.StringIO())
    assert Area.objects.count() == 0
    out = io.StringIO()
    call_command("import_areas", file=path, skip_invalid=True, stdout=out)
    assert "applied): rows=3 create=2 update=0 errors=1" in out.getvalue()
    assert Area.objects.count() == 2


def test_import_min_confidence_leaves_out_unsure_rows(manager, seeded):
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.append(["ward_no", "name_en", "confidence"])
    ws.append([15, "Sure Para", 0.8])
    ws.append([15, "oad", 0.05])
    ws.append([15, "No column Para", None])
    buf = io.BytesIO()
    wb.save(buf)
    rep = svc.import_areas(
        actor=manager,
        file_name="a.xlsx",
        content=buf.getvalue(),
        dry_run=False,
        min_confidence=0.3,
    )
    assert (rep.rows, rep.create, rep.low_confidence) == (2, 2, 1)
    assert set(Area.objects.values_list("name_en", flat=True)) == {"Sure Para", "No column Para"}


def test_import_creates_updates_and_rolls_back_as_a_batch(manager, ward):
    existing = svc.save_area(
        actor=manager, instance=None, data={"ward_id": ward.pk, "name_en": "Azimpur"}
    )
    data = xlsx(
        [
            (15, "azimpur", "আজিমপুর", "Green", "Azimpur Colony"),
            (15, "Dhanmondi", "ধানমন্ডি", "", ""),
            ("১৬", "Kalabagan", "", "Z2", ""),
        ]
    )
    rep = svc.import_areas(actor=manager, file_name="areas.xlsx", content=data, dry_run=False)
    assert (rep.create, rep.update, rep.errors) == (2, 1, [])
    batch = AreaImportBatch.objects.get(pk=rep.batch_id)
    assert (batch.created_count, batch.updated_count, batch.status) == (2, 1, "APPLIED")
    existing.refresh_from_db()
    assert existing.name_bn == "আজিমপুর" and existing.aliases == ["Azimpur Colony"]
    assert existing.op_zone_override.colour_name_en == "Green" and existing.source == "MANUAL"
    new = Area.objects.get(name_en="Dhanmondi")
    assert new.source == AreaSource.IMPORT and new.import_batch_id == batch.pk
    assert Area.objects.get(name_en="Kalabagan").op_zone_override.code == "Z2"  # ward 16: Purple
    assert AuditLog.objects.filter(entity="geo.area_batch", action="IMPORT").count() == 1

    svc.rollback_batch(actor=manager, batch_id=batch.pk)
    existing.refresh_from_db()
    assert (
        existing.name_bn == "" and existing.aliases == [] and existing.op_zone_override_id is None
    )
    assert Area.objects.get(name_en="Dhanmondi").is_active is False  # created: deactivated
    batch.refresh_from_db()
    assert batch.status == ImportBatchStatus.ROLLED_BACK and batch.rolled_back_at
    with pytest.raises(ConflictError) as e:
        svc.rollback_batch(actor=manager, batch_id=batch.pk)
    assert e.value.code == "AREA_BATCH_DONE"
    with pytest.raises(BusinessRuleError):
        svc.rollback_batch(actor=manager, batch_id="00000000-0000-0000-0000-000000000000")


def test_reimport_after_a_rollback_reactivates_instead_of_failing(manager, ward):
    data = xlsx([(15, "Dhanmondi", "", "", "")])
    first = svc.import_areas(actor=manager, file_name="a.xlsx", content=data, dry_run=False)
    svc.rollback_batch(actor=manager, batch_id=first.batch_id)
    again = svc.import_areas(actor=manager, file_name="a.xlsx", content=data, dry_run=False)
    assert (again.create, again.update) == (0, 1)
    assert Area.objects.get(name_en="Dhanmondi").is_active is True


def test_csv_files_are_read_and_a_broken_file_is_refused(manager, ward):
    csv_bytes = "ward_no,name_en,name_bn\n15,Azimpur,আজিমপুর\n".encode("utf-8-sig")
    rep = svc.import_areas(actor=manager, file_name="a.csv", content=csv_bytes, dry_run=False)
    assert rep.create == 1 and Area.objects.get(name_en="Azimpur").name_bn == "আজিমপুর"
    with pytest.raises(BusinessRuleError) as e:
        svc.import_areas(actor=manager, file_name="a.xlsx", content=b"not a workbook", dry_run=True)
    assert e.value.code == "AREA_FILE_INVALID"


def test_the_template_has_the_columns_and_an_instructions_sheet():
    wb = load_workbook(io.BytesIO(svc.template_xlsx()))
    assert [c.value for c in wb["areas"][1]] == list(svc.TEMPLATE_COLUMNS)
    assert wb.sheetnames == ["areas", "instructions"]
    # the example row round-trips through the importer's validator
    rows = svc.read_rows("t.xlsx", svc.template_xlsx())
    assert rows[0]["name_en"] == "Dhanmondi"


# ------------------------------------------------------------------ unlisted areas


def test_unlisted_add_creates_an_officer_added_area_and_links_the_request(manager, ward):
    item = svc.report_unlisted(actor=None, ward=ward, text="  New  Basti ", source_ref="APP-1")
    assert svc.report_unlisted(actor=None, ward=ward, text="new basti").pk == item.pk  # no repeats
    area = svc.add_unlisted_to_ward(
        actor=manager, unlisted_id=item.pk, ward_id=ward.pk, name_en="New Basti", name_bn="নতুন বস্তি"
    )
    item.refresh_from_db()
    assert area.source == AreaSource.OFFICER_ADDED and item.status == UnlistedStatus.ADDED
    assert item.area_id == area.pk and item.resolved_at
    with pytest.raises(ConflictError) as e:
        svc.add_unlisted_to_ward(actor=manager, unlisted_id=item.pk, ward_id=ward.pk, name_en="x")
    assert e.value.code == "UNLISTED_RESOLVED"


def test_unlisted_dismiss_and_adding_an_existing_name_reuses_it(manager, ward):
    existing = svc.save_area(
        actor=manager, instance=None, data={"ward_id": ward.pk, "name_en": "Known"}
    )
    a = svc.report_unlisted(actor=None, ward=ward, text="known")
    assert (
        svc.add_unlisted_to_ward(
            actor=manager, unlisted_id=a.pk, ward_id=ward.pk, name_en="Known"
        ).pk
        == existing.pk
    )
    b = svc.report_unlisted(actor=None, ward=ward, text="spam")
    assert svc.dismiss_unlisted(actor=manager, unlisted_id=b.pk).status == UnlistedStatus.DISMISSED
    with pytest.raises(BusinessRuleError):
        svc.report_unlisted(actor=None, ward=ward, text="   ")
    with pytest.raises(BusinessRuleError):
        svc.add_unlisted_to_ward(
            actor=manager,
            unlisted_id="00000000-0000-0000-0000-000000000000",
            ward_id=ward.pk,
            name_en="x",
        )


# ------------------------------------------------------------------ API


def test_area_endpoints_need_the_right_permissions(actor, grant, ward):
    assert api(actor).get(G + "areas/").status_code == 403
    grant(actor, "page.map")
    assert api(actor).get(G + "areas/").status_code == 200
    for method, path in (("post", "areas/"), ("post", "areas/import/"), ("get", "areas/batches/")):
        assert getattr(api(actor), method)(G + path, {}, format="json").status_code == 403
    assert (
        api(actor)
        .post(f"{G}wards/{ward.pk}/areas/bulk-text/", {"text": "x"}, format="json")
        .status_code
        == 403
    )
    assert api(actor).get(G + "areas/unlisted/").status_code == 403


def test_search_crud_and_override_through_the_api(manager, ward):
    c = api(manager)
    made = c.post(
        G + "areas/",
        {"ward_id": str(ward.pk), "name_en": "Motijheel", "name_bn": "মতিঝিল"},
        format="json",
    )
    assert made.status_code == 201
    body = made.json()
    assert (
        body["ward_number"] == 15
        and body["zone_is_override"] is False
        and body["effective_op_zone_code"] == "Z1"
    )
    hit = c.get(G + "areas/?q=মতিঝিল").json()
    assert [r["name_en"] for r in hit] == ["Motijheel"]
    green = OpZone.objects.get(colour_name_en="Green")
    upd = c.patch(
        f"{G}areas/{body['id']}/", {"op_zone_override_id": str(green.pk)}, format="json"
    ).json()
    assert upd["zone_is_override"] is True and upd["effective_op_zone_code"] == "Z2"
    assert [r["id"] for r in c.get(f"{G}areas/?zone={green.pk}").json()] == [body["id"]]
    dup = c.post(G + "areas/", {"ward_id": str(ward.pk), "name_en": "motijheel"}, format="json")
    assert dup.status_code == 409 and dup.json()["code"] == "AREA_EXISTS"
    off = c.patch(f"{G}areas/{body['id']}/", {"is_active": False}, format="json").json()
    assert off["is_active"] is False and c.get(G + "areas/?q=moti").json() == []
    assert len(c.get(G + "areas/?q=moti&include_inactive=1").json()) == 1


def test_text_box_api_previews_then_applies(manager, ward):
    c = api(manager)
    url = f"{G}wards/{ward.pk}/areas/bulk-text/"
    prev = c.post(url, {"text": "Azimpur | আজিমপুর\nLalbagh"}, format="json").json()
    assert prev["applied"] is False and len(prev["added"]) == 2
    assert Area.objects.count() == 0
    done = c.post(url, {"text": "Azimpur | আজিমপুর\nLalbagh", "apply": True}, format="json").json()
    assert done["applied"] is True and Area.objects.filter(ward=ward).count() == 2
    assert c.get(f"{G}wards/{ward.pk}/areas/text/").json()["text"] == "Azimpur | আজিমপুর\nLalbagh"


def test_import_template_and_batches_through_the_api(manager, ward):
    c = api(manager)
    tpl = c.get(G + "areas/template/")
    assert tpl.status_code == 200 and tpl["Content-Disposition"].endswith('areas_template.xlsx"')
    from django.core.files.uploadedfile import SimpleUploadedFile

    up = SimpleUploadedFile("a.xlsx", xlsx([(15, "Azimpur", "", "", "")]))
    dry = c.post(G + "areas/import/", {"file": up, "dry_run": "true"}, format="multipart").json()
    assert dry["create"] == 1 and dry["batch_id"] is None and Area.objects.count() == 0
    up = SimpleUploadedFile("a.xlsx", xlsx([(15, "Azimpur", "", "", "")]))
    done = c.post(G + "areas/import/", {"file": up, "dry_run": "false"}, format="multipart").json()
    assert done["batch_id"] and Area.objects.count() == 1
    batches = c.get(G + "areas/batches/").json()
    assert batches[0]["created_count"] == 1
    back = c.post(f"{G}areas/batches/{done['batch_id']}/rollback/")
    assert back.status_code == 200 and back.json()["status"] == "ROLLED_BACK"
    bad = SimpleUploadedFile("a.xlsx", xlsx([(99, "X", "", "", "")]))
    err = c.post(G + "areas/import/", {"file": bad, "dry_run": "false"}, format="multipart")
    assert err.status_code == 422 and err.json()["code"] == "AREA_IMPORT_ERRORS"


def test_a_zone_scoped_manager_cannot_touch_other_zones_or_import(django_user_model, grant, seeded):
    blue = OpZone.objects.get(colour_name_en="Blue")
    user = django_user_model.objects.create_user(
        "zs@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(
        user, "page.settings", "geo.area_manage", scope_type=ScopeType.OP_ZONE, scope_ids=[blue.pk]
    )
    own, other = Ward.objects.get(number=30), Ward.objects.get(number=15)  # Blue / Purple
    c = api(user)
    assert (
        c.post(G + "areas/", {"ward_id": str(own.pk), "name_en": "Mine"}, format="json").status_code
        == 201
    )
    assert (
        c.post(
            G + "areas/", {"ward_id": str(other.pk), "name_en": "Not mine"}, format="json"
        ).status_code
        == 403
    )
    far = Area.objects.create(ward=other, name_en="Far")
    assert c.patch(f"{G}areas/{far.pk}/", {"name_en": "Changed"}, format="json").status_code == 404
    assert [r["name_en"] for r in c.get(G + "areas/").json()] == ["Mine"]
    assert (
        c.post(f"{G}wards/{other.pk}/areas/bulk-text/", {"text": "x"}, format="json").status_code
        == 404
    )
    assert c.post(G + "areas/import/", {}, format="multipart").status_code == 403  # DSCC-wide only


def test_unlisted_queue_api(django_user_model, grant, seeded):
    officer = django_user_model.objects.create_user(
        "of@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(officer, "geo.area_add_unlisted")
    ward = Ward.objects.get(number=15)
    item = svc.report_unlisted(actor=None, ward=ward, text="Hidden Basti", source_ref="APP-9")
    c = api(officer)
    rows = c.get(G + "areas/unlisted/?status=PENDING").json()
    assert [(r["text"], r["ward_number"]) for r in rows] == [("Hidden Basti", 15)]
    added = c.post(
        f"{G}areas/unlisted/{item.pk}/add/",
        {"ward": str(ward.pk), "name_bn": "লুকানো বস্তি"},
        format="json",
    )
    assert added.status_code == 201 and added.json()["name_en"] == "Hidden Basti"
    assert added.json()["source"] == "OFFICER_ADDED"
    second = svc.report_unlisted(actor=None, ward=ward, text="Junk")
    assert c.post(f"{G}areas/unlisted/{second.pk}/dismiss/").json()["status"] == "DISMISSED"
    assert c.post(f"{G}areas/unlisted/{second.pk}/dismiss/").status_code == 409


def test_default_roles_hold_the_new_permissions(seeded):
    call_command("seed_permissions", verbosity=0)
    call_command("seed_roles", verbosity=0)
    from apps.iam.models import Role

    def codes(role):
        return set(Role.objects.get(code=role).permissions.values_list("code", flat=True))

    assert {"geo.area_manage", "geo.area_add_unlisted"} <= codes("dscc_admin")
    assert "geo.area_manage" in codes("super_admin")
    for role in ("cro", "verification_officer"):
        assert "geo.area_add_unlisted" in codes(role) and "geo.area_manage" not in codes(role)
