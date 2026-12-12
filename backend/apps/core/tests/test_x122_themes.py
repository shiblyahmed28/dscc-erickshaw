"""X12.2: the appearance editor's server side. What an administrator types is checked before it is
kept, publishing is refused when text would not be readable, and the stylesheet carries only
validated values."""

import re

import pytest
from django.db import IntegrityError, transaction
from rest_framework.test import APIClient

from apps.core import theme_tokens as tt
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AppearanceTheme, AuditLog
from apps.iam.models import Permission, Role, RolePermission
from apps.iam.tests.conftest import make_actor, rbac  # noqa: F401  (fixtures)

pytestmark = pytest.mark.django_db

BASE = "/api/v1/core/appearance/themes/"
CSS = "/api/v1/public/appearance.css"


def client_of(user) -> APIClient:
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def admin(make_actor):  # noqa: F811
    return make_actor("dscc_admin")


@pytest.fixture
def api(admin):
    return client_of(admin)


def draft(api, style="poth", **tokens):
    return api.put(f"{BASE}{style}/draft/", {"tokens": tokens}, format="json")


def publish(api, style="poth"):
    return api.post(f"{BASE}{style}/publish/")


# ----------------------------------------------------------------------- the rules themselves


@pytest.mark.parametrize(
    ("token", "value"),
    [
        ("bg", "red"),
        ("bg", "#12345"),
        ("bg", "#GGGGGG"),
        ("bg", "#FFF"),
        ("bg", "#FFFFFFFF"),
        ("bg", "#FFFFFF\n"),
        ("bg", " #FFFFFF"),
        ("ink", "#000000;}body{display:none"),
        ("ink", "url(//evil.example/x.png)"),
        ("ink", 123456),
        ("radius", -1),
        ("radius", 19),
        ("radius", "5"),
        ("radius", 4.5),
        ("radius", True),
        ("font-head", "Comic Sans MS"),
        ("font-head", "anek'; } body { color: red"),
        ("font-sans", "https://evil.example/f.woff2"),
        ("text-size", "huge"),
        ("--bg", "#FFFFFF"),
        ("custom-css", "body{}"),
        ("brand2", "#000000"),
    ],
)
def test_a_bad_value_or_an_unknown_token_is_refused(token, value):
    with pytest.raises(Exception) as e:
        tt.validate("poth", {token: value})
    assert getattr(e.value, "code", "") == "THEME_INVALID"


def test_an_unknown_style_is_refused():
    with pytest.raises(BusinessRuleError) as e:
        tt.validate("neon", {})
    assert e.value.code == "THEME_INVALID"


def test_values_are_normalised_and_the_rest_is_the_built_in_look():
    out = tt.validate("poth", {"bg": "#abcdef", "radius": 12, "font-head": "tiro"})
    assert out["bg"] == "#ABCDEF" and out["radius"] == 12 and out["font-head"] == "tiro"
    assert out["ink"] == tt.DEFAULTS["poth"]["ink"]
    assert set(out) == {t.key for t in tt.TOKENS}


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        ("#000000", "#FFFFFF", 21.0),
        ("#FFFFFF", "#FFFFFF", 1.0),
        ("#767676", "#FFFFFF", 4.54),  # the well-known smallest grey that passes AA on white
        ("#777777", "#FFFFFF", 4.48),
        ("#FFC629", "#121418", 11.73),
    ],
)
def test_the_contrast_ratio_matches_known_pairs(a, b, expected):
    assert tt.ratio(a, b) == pytest.approx(expected, abs=0.02)
    assert tt.ratio(b, a) == pytest.approx(expected, abs=0.02)


@pytest.mark.parametrize("style", ["nothi", "poth"])
def test_the_built_in_looks_of_the_new_styles_pass_the_gate_on_their_own_merit(style):
    tokens = tt.DEFAULTS[style]
    for row in tt.contrast_report(style, tokens):
        assert row["ratio"] >= row["minimum"], (style, row["id"], row["ratio"])


def test_the_built_in_values_are_never_held_against_the_minimum():
    # classic's amber "in progress" is 2.95:1 on white, under 3:1: it ships that way
    report = {r["id"]: r for r in tt.contrast_report("classic", tt.DEFAULTS["classic"])}
    assert report["warn-surface"]["ratio"] < 3.0 and report["warn-surface"]["ok"] is True
    changed = tt.validate("classic", {"warn": "#C98B00", "surface": "#FFFFFE"})
    assert {r["id"]: r for r in tt.contrast_report("classic", changed)}["warn-surface"][
        "ok"
    ] is False


def test_the_css_holds_only_checked_values():
    tokens = tt.validate("poth", {"bg": "#abcdef", "radius": 12, "text-size": "large"})
    css = tt.render_css("poth", tokens, note=" v1")
    assert css.startswith("/* poth v1 */\nhtml:root[data-ui='poth']{--bg:#ABCDEF;")
    assert "--radius:12px;" in css and "--font-size-base:17px;" in css
    assert "--font-head:'Anek Bangla Variable'" in css
    body = css.split("{", 1)[1].rsplit("}", 1)[0]
    assert all(
        re.fullmatch(r"--[a-z-]+:[#A-Za-z0-9 ,.'_\-]+;", d + ";") for d in body.split(";")[:-1]
    )
    # a stored row is not trusted either
    with pytest.raises(Exception):  # noqa: B017
        tt.render_css("poth", {**tokens, "bg": "red;}"})


# ------------------------------------------------------------------------------ the API


def test_the_editor_gets_its_definitions_and_the_built_in_values(api):
    body = api.get(BASE).json()
    assert {t["key"] for t in body["tokens"]} == set(tt.DEFAULTS["poth"])
    assert {f["id"] for f in body["fonts"]} == set(tt.FONTS)
    assert body["defaults"]["poth"]["bg"] == "#F4F3EF"
    assert body["styles"]["poth"] == {"published": None, "draft": None}
    assert {p["id"] for p in body["pairs"]} >= {"ink-bg", "primary-brand", "signal"}


def test_a_draft_is_kept_per_author_and_changes_nothing_for_users(api, make_actor):  # noqa: F811
    response = draft(api, bg="#ABCDEF")
    assert response.status_code == 200
    assert response.json()["status"] == "DRAFT" and response.json()["tokens"]["bg"] == "#ABCDEF"
    assert draft(api, bg="#ABCDE0").status_code == 200  # the same row, updated
    assert AppearanceTheme.objects.filter(style="poth").count() == 1

    other = client_of(make_actor("dscc_admin"))
    assert other.get(BASE).json()["styles"]["poth"]["draft"] is None  # not visible to another admin
    assert draft(other, bg="#111111").status_code == 200
    assert AppearanceTheme.objects.filter(style="poth").count() == 2
    assert "#ABCDE0" not in APIClient().get(CSS).content.decode()  # nobody sees a draft


def test_the_api_refuses_what_the_rules_refuse(api):
    assert draft(api, bg="red").status_code == 422
    assert draft(api, radius=40).status_code == 422
    assert draft(api, **{"font-head": "Papyrus"}).status_code == 422
    assert draft(api, **{"--bg": "#FFFFFF"}).status_code == 422
    assert draft(api, style="neon", bg="#FFFFFF").status_code == 404
    assert not AppearanceTheme.objects.exists()


def test_a_low_contrast_look_cannot_be_published_even_through_the_api(api):
    assert (
        draft(api, ink="#CCCCCC", bg="#FFFFFF").status_code == 200
    )  # a draft may be anything valid
    response = publish(api)
    body = response.json()
    assert response.status_code == 422 and body["code"] == "THEME_CONTRAST"
    failing = {r["id"] for r in body["data"]["failing"]}
    assert {"ink-bg", "ink-surface"} <= failing
    assert not AppearanceTheme.objects.filter(status="PUBLISHED").exists()
    assert "#CCCCCC" not in APIClient().get(CSS).content.decode()


def test_publishing_without_a_draft_says_so(api):
    assert publish(api).json()["code"] == "THEME_NO_DRAFT"


def test_publish_numbers_the_versions_and_archives_the_one_it_replaces(api):
    draft(api, bg="#F0F0F0")
    first = publish(api).json()
    assert (first["status"], first["version"]) == ("PUBLISHED", 1)
    draft(api, bg="#E0E0E0")
    second = publish(api).json()
    assert second["version"] == 2
    states = dict(AppearanceTheme.objects.filter(style="poth").values_list("version", "status"))
    assert states == {1: "ARCHIVED", 2: "PUBLISHED"}
    # the publish took the draft: none is left
    assert api.get(BASE).json()["styles"]["poth"]["draft"] is None
    history = api.get(f"{BASE}poth/history/").json()["versions"]
    assert [v["version"] for v in history] == [2, 1]


def test_the_database_keeps_one_published_look_per_style(api):
    draft(api, bg="#F0F0F0")
    publish(api)
    with pytest.raises(IntegrityError), transaction.atomic():
        AppearanceTheme.objects.create(style="poth", status="PUBLISHED", tokens=tt.DEFAULTS["poth"])
    AppearanceTheme.objects.create(  # another style is fine
        style="nothi", status="PUBLISHED", version=1, tokens=tt.DEFAULTS["nothi"]
    )


def test_an_older_version_can_be_restored_into_a_draft(api):
    draft(api, bg="#F0F0F0")
    publish(api)
    draft(api, bg="#E0E0E0")
    publish(api)
    restored = api.post(f"{BASE}poth/restore/", {"version": 1}, format="json").json()
    assert restored["status"] == "DRAFT" and restored["tokens"]["bg"] == "#F0F0F0"
    assert restored["based_on_version"] == 1
    assert "#E0E0E0" in APIClient().get(CSS).content.decode()  # still the published one
    assert api.post(f"{BASE}poth/restore/", {"version": 9}, format="json").json()["code"] == (
        "THEME_VERSION_UNKNOWN"
    )
    publish(api)
    assert "#F0F0F0" in APIClient().get(CSS).content.decode()


def test_the_stylesheet_is_public_has_an_etag_and_follows_a_publish(api):
    anonymous = APIClient()
    empty = anonymous.get(CSS)
    assert empty.status_code == 200 and empty["Content-Type"].startswith("text/css")
    assert empty.content == b"" and empty["X-Content-Type-Options"] == "nosniff"

    draft(api, bg="#F0F0F0", radius=9)
    publish(api)
    first = anonymous.get(CSS)
    css = first.content.decode()
    assert "html:root[data-ui='poth']{--bg:#F0F0F0;" in css and "--radius:9px;" in css
    assert "nothi" not in css and first["Cache-Control"] == "public, no-cache"
    again = anonymous.get(CSS, HTTP_IF_NONE_MATCH=first["ETag"])
    assert again.status_code == 304 and again["ETag"] == first["ETag"]

    draft(api, bg="#E0E0E0")
    publish(api)
    changed = anonymous.get(CSS, HTTP_IF_NONE_MATCH=first["ETag"])
    assert changed.status_code == 200 and changed["ETag"] != first["ETag"]
    assert "#E0E0E0" in changed.content.decode()


def test_classic_edits_the_dscc_skin_only(api):
    draft(api, style="classic", bg="#F0F0F0")
    publish(api, "classic")
    css = APIClient().get(CSS).content.decode()
    assert (
        css.count("html:root[data-skin='dscc']:not([data-ui='nothi']):not([data-ui='poth'])") == 1
    )
    assert "data-skin='light'" not in css and "data-skin='dark'" not in css


def test_a_draft_stylesheet_is_for_its_author_alone(api, make_actor):  # noqa: F811
    row_id = draft(api, bg="#E8EEFA").json()["id"]
    mine = api.get(CSS, {"draft": row_id})
    assert mine.status_code == 200 and "#E8EEFA" in mine.content.decode()
    assert mine["Cache-Control"] == "private, no-store"
    assert client_of(make_actor("dscc_admin")).get(CSS, {"draft": row_id}).status_code == 404
    assert APIClient().get(CSS, {"draft": row_id}).status_code == 404
    assert api.get(CSS, {"draft": "not-a-uuid"}).status_code == 404
    publish(api)  # once published it is no longer a draft
    assert api.get(CSS, {"draft": row_id}).status_code == 404


def test_the_public_config_names_the_fonts_a_published_look_uses(api):
    draft(api, **{"font-head": "tiro"})
    publish(api)
    fonts = APIClient().get("/api/v1/core/appearance/").json()["fonts"]
    assert fonts["poth"] == ["archivo", "noto-sans", "tiro"] and fonts["nothi"] == []


def test_every_save_and_publish_is_audited_with_old_and_new_tokens(api, admin):
    draft(api, bg="#F0F0F0")
    publish(api)
    draft(api, bg="#E0E0E0")
    publish(api)
    rows = list(AuditLog.objects.filter(entity="core.appearance_theme").order_by("id"))
    assert len(rows) == 4 and all(r.actor_user_id == admin.pk for r in rows)
    last = rows[-1]
    assert last.before is not None and last.after is not None
    assert last.before["version"] == 1 and last.before["tokens"]["bg"] == "#F0F0F0"
    assert last.after["version"] == 2 and last.after["tokens"]["bg"] == "#E0E0E0"
    first_publish = rows[1]
    assert first_publish.before is not None
    assert first_publish.before["tokens"] == tt.DEFAULTS["poth"]  # from the built-in look


def test_only_administrators_edit_and_only_with_the_publish_permission_publish(
    api,
    make_actor,  # noqa: F811
):
    operator = make_actor("data_entry_operator")
    other = client_of(operator)
    assert other.get(BASE).status_code == 403
    assert draft(other, bg="#F0F0F0").status_code == 403
    assert other.get(f"{BASE}poth/history/").status_code == 403
    assert APIClient().get(BASE).status_code == 401
    assert APIClient().put(f"{BASE}poth/draft/", {"tokens": {}}, format="json").status_code == 401

    # may edit, may not publish
    role = Role.objects.get(code="data_entry_operator")
    RolePermission.objects.create(
        role=role, permission=Permission.objects.get(code="appearance.manage")
    )
    from apps.iam.access import bump_global_version

    bump_global_version()
    assert draft(other, bg="#F0F0F0").status_code == 200
    assert publish(other).status_code == 403
    assert (
        publish(api).status_code == 422
    )  # the admin has no draft of their own: a real answer, not 403


def test_the_read_only_auditor_cannot_keep_drafts(make_actor):  # noqa: F811
    auditor = client_of(make_actor("auditor"))
    assert auditor.get(BASE).status_code == 403
    assert draft(auditor, bg="#F0F0F0").status_code == 403


def test_a_published_look_keeps_only_what_differs_from_the_built_in_one(api):
    draft(api, bg="#F0F0F0")
    publish(api)
    row = AppearanceTheme.objects.get(style="poth", status="PUBLISHED")
    assert row.tokens == {"bg": "#F0F0F0"}  # later changes to the built-in rest still reach users
    shown = api.get(BASE).json()["styles"]["poth"]["published"]
    assert (
        shown["tokens"]["bg"] == "#F0F0F0" and shown["tokens"]["ink"] == tt.DEFAULTS["poth"]["ink"]
    )
    assert tt.compact("poth", tt.validate("poth", {})) == {}


def test_muted_text_must_also_be_readable_on_the_page_background(api):
    # passes on white cards, fails on the mid-grey page behind them
    draft(api, bg="#888888", muted="#767676")
    response = publish(api)
    assert response.status_code == 422
    assert {"muted-bg"} <= {r["id"] for r in response.json()["data"]["failing"]}


def test_the_decision_uses_the_exact_ratio_not_the_rounded_one(monkeypatch):
    monkeypatch.setattr(tt, "ratio", lambda a, b: 4.496)
    rows = tt.contrast_report("poth", {**tt.DEFAULTS["poth"], "ink": "#111111"})
    row = next(r for r in rows if r["id"] == "ink-bg")
    assert row["ratio"] == 4.5 and row["ok"] is False


def test_a_draft_stylesheet_is_refused_to_anonymous_visitors(api):
    row_id = draft(api, bg="#ABCDEF").json()["id"]
    AppearanceTheme.objects.filter(pk=row_id).update(created_by=None)
    assert APIClient().get(CSS, {"draft": row_id}).status_code == 404


def test_an_unreadable_published_row_is_skipped_not_fatal(api):
    from apps.core import theme_selectors, theme_services

    draft(api, bg="#F0F0F0")
    publish(api)
    AppearanceTheme.objects.filter(style="poth", status="PUBLISHED").update(tokens={"nope": 1})
    theme_services.invalidate_css()
    assert APIClient().get(CSS).status_code == 200
    assert theme_selectors.published_fonts()["poth"] == []


def test_restore_is_noted_in_the_audit_row(api):
    draft(api, bg="#F0F0F0")
    publish(api)
    api.post(f"{BASE}poth/restore/", {"version": 1}, format="json")
    last = AuditLog.objects.filter(entity="core.appearance_theme").order_by("id").last()
    assert last is not None and last.after is not None and last.after["restored_from_version"] == 1


def test_one_unreadable_stored_row_does_not_lock_the_editor(api):
    """X12 audit: the editor reads stored rows forgivingly (the built-in value for what a later
    release no longer understands), so a single bad row cannot return 422 to every administrator;
    a new draft and a publish are still checked strictly."""
    draft(api, bg="#F0F0F0")
    publish(api)
    AppearanceTheme.objects.filter(style="poth", status="PUBLISHED").update(
        tokens={"nope": 1, "bg": "#F0F0F0", "ink": "red"}
    )
    res = api.get(BASE)
    assert res.status_code == 200
    published = res.json()["styles"]["poth"]["published"]
    assert published is not None and published["tokens"]["bg"].startswith("#")
    # a fresh draft over the unreadable published row still works, and stays strict
    assert draft(api, bg="red").status_code == 422
