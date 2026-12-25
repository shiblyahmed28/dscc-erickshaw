"""X10.8: block rules, the rich-text allowlist and the draft → publish → restore life of the
homepage's content."""

import pytest
from django.utils import timezone

from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog
from apps.homepage import blocks, sanitise, selectors, services
from apps.homepage.models import HomeBlock, HomePage, HomeVersion
from apps.homepage.tests.conftest import public

pytestmark = pytest.mark.django_db


# ------------------------------------------------------------------------------ the sanitiser
@pytest.mark.parametrize(
    ("raw", "clean"),
    [
        ("<p>Hello <b>you</b></p>", "<p>Hello <b>you</b></p>"),
        ("<script>alert(1)</script><p>x</p>", "<p>x</p>"),
        ('<p onclick="evil()">x</p>', "<p>x</p>"),
        ('<a href="javascript:alert(1)">x</a>', "x"),
        (
            '<a href="https://example.org/a?b=1">x</a>',
            '<a href="https://example.org/a?b=1" rel="noopener">x</a>',
        ),
        ('<a href="citizen/">x</a>', '<a href="citizen/" rel="noopener">x</a>'),
        ("<img src=x onerror=alert(1)>", ""),
        ("<style>body{display:none}</style>ok", "ok"),
        ("a < b & c", "a &lt; b &amp; c"),
        ("<p>unclosed <b>bold", "<p>unclosed <b>bold</b></p>"),
        ('<iframe src="https://evil"></iframe>safe', "safe"),
        ("<ul><li>one</li><li>two</li></ul>", "<ul><li>one</li><li>two</li></ul>"),
    ],
)
def test_rich_text_keeps_only_the_allowlist(raw, clean):
    assert sanitise.clean_html(raw) == clean


@pytest.mark.parametrize(
    "href", ["javascript:x", "data:text/html,x", "  vbscript:x", "//evil.example"]
)
def test_unsafe_links_are_dropped(href):
    assert sanitise.safe_href(href) == ""


# ------------------------------------------------------------------------------ block rules
def bad(block_type, data):
    with pytest.raises(BusinessRuleError) as e:
        blocks.validate(block_type, data)
    assert e.value.code == "HOMEPAGE_INVALID"
    return e.value


def test_a_fee_is_only_a_code_never_a_typed_amount():
    bad("FEE_TABLE", {"items": [{"fee_codes": ["FORM"], "amount": "100"}]})
    bad("FEE_TABLE", {"items": [{"fee_codes": ["NOT_A_FEE"]}]})
    bad("FEE_TABLE", {"items": [{"fee_codes": []}]})
    bad("STEPS", {"items": [{"title_bn": "x", "title_en": "x", "fee_code": "NOT_A_FEE"}]})
    ok = blocks.validate("FEE_TABLE", {"items": [{"fee_codes": ["REG_2P", "REG_4P"]}]})
    assert ok["items"][0]["fee_codes"] == ["REG_2P", "REG_4P"]


def test_the_fine_code_cannot_be_put_on_the_homepage():
    bad("FEE_TABLE", {"items": [{"fee_codes": ["FINE"]}]})


def test_unknown_types_actors_styles_and_screens_are_refused():
    bad("SCRIPT", {})
    bad("STEPS", {"items": [{"actor": "mayor", "title_bn": "x", "title_en": "x"}]})
    bad("STEPS", {"layout": "wide", "items": []})
    bad("CTA", {"label_bn": "x", "label_en": "x", "href": "javascript:alert(1)"})
    bad("CTA", {"label_bn": "x", "label_en": "x", "href": "/ok", "style": "huge"})
    bad("PICTURE_GUIDE", {"steps": [{"screen": "nope", "title_bn": "x", "title_en": "x"}]})
    bad("NOTICES", {"limit": 0})
    bad("NOTICES", {"limit": "5"})
    bad("TEXT", "not an object")
    bad("FAQ", {"items": "x"})


def test_text_block_is_cleaned_on_the_way_in():
    data = blocks.validate(
        "TEXT", {"body_bn": "<script>x</script><p>ক</p>", "body_en": '<p onclick="x">a</p>'}
    )
    assert data["body_bn"] == "<p>ক</p>" and data["body_en"] == "<p>a</p>"


def test_too_many_items_and_long_text_are_refused():
    bad("CHECKLIST", {"items": [{"text_bn": "a", "text_en": "a"}] * 61})
    bad("CHECKLIST", {"items": [{"text_bn": "a" * 301, "text_en": "a"}]})


# ------------------------------------------------------------------------------ pages
def page(admin, slug="rules", **over):
    values = {"title_bn": "নিয়ম", "title_en": "Rules"} | over
    return services.create_page(actor=admin, slug=slug, **values)


def test_a_page_needs_a_clean_unused_address(admin):
    page(admin)
    with pytest.raises(BusinessRuleError) as e:
        page(admin)
    assert e.value.code == "HOMEPAGE_SLUG_TAKEN"
    for slug in ("Has Space", "UPPER", "api", "a/b", "-x", ""):
        with pytest.raises(BusinessRuleError):
            page(admin, slug=slug)


def test_colour_icon_and_menu_come_from_the_lists(admin):
    for over in (
        {"colour": "pink"},
        {"icon": "rocket"},
        {"menu": "SIDE"},
        {"apply_path": "javascript:x"},
    ):
        with pytest.raises(BusinessRuleError):
            page(admin, slug="x", **over)


def test_the_home_page_cannot_be_removed_hidden_or_moved(admin):
    home = HomePage.objects.create(slug="home", kind="HOME", title_bn="হোম", title_en="Home")
    with pytest.raises(BusinessRuleError):
        services.delete_page(actor=admin, page=home)
    with pytest.raises(BusinessRuleError):
        services.update_page(actor=admin, page=home, is_visible=False)
    with pytest.raises(BusinessRuleError):
        services.update_page(actor=admin, page=home, slug="start")


def test_pages_and_blocks_reorder_and_the_order_must_name_every_row(admin):
    a, b, c = page(admin, "a"), page(admin, "b"), page(admin, "c")
    services.reorder_pages(actor=admin, ids=[str(c.pk), str(a.pk), str(b.pk)])
    assert [p.slug for p in HomePage.objects.order_by("position")] == ["c", "a", "b"]
    with pytest.raises(BusinessRuleError):
        services.reorder_pages(actor=admin, ids=[str(a.pk)])
    with pytest.raises(BusinessRuleError):
        services.reorder_pages(actor=admin, ids=[str(a.pk), str(a.pk), str(b.pk)])
    x = services.add_block(
        actor=admin, page=a, block_type="CTA", data={"label_bn": "ক", "label_en": "a", "href": "/x"}
    )
    y = services.add_block(actor=admin, page=a, block_type="TEXT", data={})
    services.reorder_blocks(actor=admin, page=a, ids=[str(y.pk), str(x.pk)])
    assert [str(k.pk) for k in HomeBlock.objects.filter(page=a)] == [str(y.pk), str(x.pk)]
    with pytest.raises(BusinessRuleError):
        services.reorder_blocks(actor=admin, page=a, ids=[str(x.pk)])


def test_every_write_is_audited(admin):
    p = page(admin)
    services.update_page(actor=admin, page=p, title_en="New")
    blk = services.add_block(actor=admin, page=p, block_type="TEXT", data={})
    services.delete_block(actor=admin, block=blk)
    services.delete_page(actor=admin, page=p)
    entities = list(
        AuditLog.objects.filter(entity__startswith="homepage.").values_list("entity", flat=True)
    )
    assert entities.count("homepage.page") == 3 and entities.count("homepage.block") == 2


# ------------------------------------------------------------------------------ versions
def test_an_edit_is_invisible_until_published_then_visible_and_restorable(admin):
    p = page(admin, "about", title_en="About")
    services.add_block(actor=admin, page=p, block_type="TEXT", data={"body_en": "<p>first</p>"})
    assert selectors.public_payload("en") is None  # nothing published yet
    v1 = services.publish(actor=admin)
    assert v1.version == 1
    live = public("en")
    assert [pg["slug"] for pg in live["pages"]] == ["about"]
    # edit the draft: the public site does not change
    services.update_page(actor=admin, page=p, title_en="About us")
    blk = p.blocks.first()
    services.update_block(actor=admin, block=blk, data={"body_en": "<p>second</p>"})
    assert selectors.has_unpublished_changes() is True
    assert public("en")["pages"][0]["title"] == "About"
    v2 = services.publish(actor=admin, note="reworded")
    assert v2.version == 2 and v2.note == "reworded"
    assert public("en")["pages"][0]["title"] == "About us"
    # restore version 1 into the draft; nothing goes live until it is published
    services.restore(actor=admin, version=1)
    assert HomePage.objects.get(slug="about").title_en == "About"
    assert public("en")["pages"][0]["title"] == "About us"
    assert selectors.has_unpublished_changes() is True
    v3 = services.publish(actor=admin)
    assert v3.version == 3 and public("en")["pages"][0]["title"] == "About"
    assert HomeVersion.objects.count() == 3  # history is kept


def test_publishing_without_changes_is_refused(admin):
    page(admin)
    services.publish(actor=admin)
    with pytest.raises(BusinessRuleError) as e:
        services.publish(actor=admin)
    assert e.value.code == "HOMEPAGE_NOTHING_TO_PUBLISH"


def test_restoring_an_unknown_version_is_refused(admin):
    with pytest.raises(BusinessRuleError) as e:
        services.restore(actor=admin, version=9)
    assert e.value.code == "HOMEPAGE_VERSION_UNKNOWN"


def test_restore_removes_pages_the_old_version_did_not_have(admin):
    page(admin, "one")
    services.publish(actor=admin)
    page(admin, "two")
    services.publish(actor=admin)
    services.restore(actor=admin, version=1)
    assert list(HomePage.objects.values_list("slug", flat=True)) == ["one"]


def test_a_published_version_cannot_be_deleted_through_the_admin_site(rf):
    from django.contrib import admin as dj_admin

    request = rf.get("/")
    model_admin = dj_admin.site._registry[HomeVersion]
    assert not model_admin.has_delete_permission(request)
    assert not model_admin.has_change_permission(request)


def test_the_preview_token_is_signed_and_expires(admin, monkeypatch):
    token = services.preview_token(actor=admin)
    assert services.check_preview(token) is True
    assert services.check_preview(token + "x") is False
    assert services.check_preview("") is False
    monkeypatch.setattr(services, "PREVIEW_MAX_AGE", -1)
    assert services.check_preview(token) is False


def test_the_registration_steps_are_in_the_order_the_system_follows():
    """X11, I-64: submit → fitness fee → inspection → registration fee → DSCC's check →
    decision → handover (REVISION_W); the page told citizens another order."""
    import json
    from pathlib import Path

    from apps.homepage import seed

    pages = json.loads((Path(seed.__file__).parent / "seed_content.json").read_text("utf-8"))
    page = next(p for p in pages["pages"] if p["slug"] == "erickshaw")
    items = next(b for b in page["blocks"] if b["type"] == "STEPS")["data"]["items"]
    fees = [i["fee_code"] or "+".join(i["fee_codes"]) for i in items]
    assert [i["actor"] for i in items[3:]] == ["you", "police", "you", "dscc", "dscc", "you"]
    assert fees[3:] == ["FITNESS", "", "REG_2P+REG_4P", "", "", ""]


# ----------------------------------------------------------- the corrected texts (migration 0002)
def test_the_payment_texts_are_corrected_and_an_edited_text_stays():
    from importlib import import_module

    from django.apps import apps as registry

    mig = import_module("apps.homepage.migrations.0002_payment_and_help_texts")
    old = "Mobile banking or card"
    seeded = next(k for k, v in mig.TEXTS.items() if v == old)
    page = HomePage.objects.create(slug="walk", title_bn="ক", title_en="A")
    ours = HomeBlock.objects.create(
        page=page, type="TEXT", position=90, data={"a": [{"b": seeded}]}
    )
    theirs = HomeBlock.objects.create(page=page, type="TEXT", position=91, data={"a": f"{seeded}!"})
    live = HomeVersion.objects.create(
        version=900, snapshot={"x": seeded}, published_at=timezone.now()
    )

    mig.forward(registry, None)
    for row in (ours, theirs, live):
        row.refresh_from_db()
    assert ours.data == {"a": [{"b": old}]}
    assert theirs.data == {"a": f"{seeded}!"}
    assert live.snapshot == {"x": seeded}  # a published version is never edited
    newest = HomeVersion.objects.latest("version")
    assert (newest.version, newest.snapshot) == (live.version + 1, {"x": old})

    mig.forward(registry, None)  # a second run changes nothing
    assert HomeVersion.objects.latest("version") == newest
    mig.backward(registry, None)
    ours.refresh_from_db()
    assert ours.data == {"a": [{"b": seeded}]}
