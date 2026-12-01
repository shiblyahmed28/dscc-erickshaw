"""X1.5: the generated document sections follow the code. ``make check-docs`` (part of
``make ci``) compares the real files; these tests prove the generator and the check themselves."""

import io

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.iam import docgen
from apps.iam.registry import DEFAULT_ROLES, PERMISSIONS


def document(section, body="old"):
    begin, end = docgen.markers(section)
    return f"# Title\n\nbefore\n\n{begin}\n\n{body}\n\n{end}\n\nafter\n"


def test_the_rbac_section_lists_every_permission_and_role_of_the_registry():
    text = docgen.render("rbac")
    for p in PERMISSIONS:
        assert f"| `{p.code}` |" in text, p.code
    for r in DEFAULT_ROLES:
        assert f"| `{r.code}` |" in text, r.code
    row = next(line for line in text.splitlines() if line.startswith("| `case.view` |"))
    assert "cro, " in row and "officer" in row and "case_officer" not in row


def test_a_changed_role_grant_changes_the_section(monkeypatch):
    before = docgen.render("rbac")
    monkeypatch.setattr(docgen, "DEFAULT_ROLES", DEFAULT_ROLES[:-1])
    assert docgen.render("rbac") != before


def test_the_api_section_names_methods_and_permissions():
    got = {(p, m): a for p, m, a in docgen.endpoints()}
    assert got[("/api/v1/enforcement/cases/", "POST")] == "`violation.record`"
    assert got[("/api/v1/enforcement/cases/", "GET")] == "`case.manage` or `case.view`"
    assert any(
        p.startswith("/api/v1/citizen/") and a == "IsCitizenUser" for (p, _), a in got.items()
    )
    assert not any("(?P" in p or "<" in p for p, _ in got)


def test_routes_nobody_can_call_are_left_out_and_extra_checks_are_named():
    got = {(p, m): a for p, m, a in docgen.endpoints()}
    assert ("/api/v1/fleet/chassis/{pk}/", "PUT") not in got  # no permission declared: refused
    assert ("/api/v1/workflow/policies/{pk}/", "PATCH") not in got  # method not allowed
    assert not any(".*" in p for p, _ in got)
    assert "both are needed" in got[("/api/v1/finance/payments/{pk}/verify/", "POST")]
    missing = [route for route in docgen.EXTRA_CHECKS if route not in got]
    assert not missing, missing


def test_the_database_section_lists_every_managed_table_with_its_columns():
    text = docgen.render("database")
    for model in docgen.project_models():
        assert f"| `{model._meta.db_table}` |" in text, model.__name__
    row = next(line for line in text.splitlines() if line.startswith("| `enf_offence_fine` |"))
    assert "repeat_amount" in row and "enf_offence_fine_nonneg" in row


def test_the_database_section_lists_the_values_of_the_enums():
    text = docgen.render("database")
    row = next(line for line in text.splitlines() if "| ApplicationState |" in line)
    assert "REGISTRATION_FEE_DUE" in row and "COLLECTED" in row
    assert any(name == "CaseStatus" for _app, name, _values in docgen.project_enums())


def test_the_output_is_the_same_every_time():
    for section in docgen.DOCUMENTS:
        assert docgen.render(section) == docgen.render(section)


def test_splice_replaces_only_between_the_markers_and_refuses_bad_markers():
    out = docgen.splice(document("rbac"), "rbac", "new")
    assert "new" in out and "old" not in out
    assert out.startswith("# Title\n\nbefore\n\n") and out.endswith("\n\nafter\n")
    begin, end = docgen.markers("rbac")
    for bad in ("no markers", f"{end}\n{begin}", document("rbac") + begin):
        with pytest.raises(ValueError, match=r"BEGIN GENERATED|comes before"):
            docgen.splice(bad, "rbac", "x")


def run(monkeypatch, text, *args):
    monkeypatch.setattr("sys.stdin", io.StringIO(text))
    out = io.StringIO()
    call_command("gen_docs", *args, stdout=out)
    return out.getvalue()


def test_the_check_fails_on_a_stale_section_and_passes_on_a_fresh_one(monkeypatch):
    with pytest.raises(CommandError, match="out of date"):
        run(monkeypatch, document("rbac"), "rbac", "--check")
    fresh = docgen.splice(document("rbac"), "rbac", docgen.render("rbac"))
    assert "up to date" in run(monkeypatch, fresh, "rbac", "--check")
