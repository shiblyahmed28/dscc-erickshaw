"""The first published homepage (X10.8): the mockup's content (four services, the e-rickshaw
picture guide, fees, FAQ, contact, notices) as the draft, then published as version 1.

Idempotent in the only way that is safe for editors: when any page exists it does nothing, so a
re-run never overwrites what an administrator wrote. ``seed_content.json`` holds the texts (fee
blocks hold fee **codes**, never amounts); the logo and the hero photo come from
``docs/images/`` when that folder is reachable (a developer's checkout), else from
``seed_assets/`` (the same pictures, the hero as WebP)."""

import json
from datetime import date
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile

from . import selectors, services
from .models import HomePage, HomeVersion

HERE = Path(__file__).parent
ASSETS = HERE / "seed_assets"
LOGO_ALT = ("সিটি কর্পোরেশনের লোগো", "Logo of the city corporation")
HERO_ALT = ("ঢাকার রাস্তায় নিবন্ধিত ই-রিকশা", "A registered e-rickshaw on a Dhaka street")


def _find(*candidates: Path) -> Path | None:
    return next((p for p in candidates if p.is_file()), None)


def _import_image(actor: Any, path: Path | None, alt: tuple[str, str], mime_name: str) -> Any:
    if path is None:
        return None
    upload = SimpleUploadedFile(mime_name, path.read_bytes())
    return services.upload_media(actor=actor, uploaded_file=upload, alt_bn=alt[0], alt_en=alt[1])


def seed(actor: Any = None) -> dict[str, int]:
    """Build and publish the first version. Returns what it made (all zero when it did nothing)."""
    if HomePage.objects.exists() or HomeVersion.objects.exists():
        return {"pages": 0, "blocks": 0, "notices": 0}
    content = json.loads((HERE / "seed_content.json").read_text(encoding="utf-8"))
    root = Path(settings.BASE_DIR).parent / "docs" / "images"
    logo = _import_image(actor, _find(root / "logo.png", ASSETS / "logo.png"), LOGO_ALT, "logo.png")
    hero = _import_image(
        actor,
        _find(ASSETS / "erickshaw.webp", root / "erickshaw.png"),
        HERO_ALT,
        "erickshaw.webp",
    )
    services.set_site(
        actor=actor, logo_id=str(logo.pk) if logo else None, hero_id=str(hero.pk) if hero else None
    )
    blocks = 0
    for position, p in enumerate(content["pages"], start=1):
        if p["kind"] == "HOME":
            page = HomePage(slug=p["slug"], kind="HOME")
            for key in ("title_bn", "title_en", "summary_bn", "summary_en", "colour", "icon"):
                setattr(page, key, p[key])
            page.menu, page.position, page.apply_path = p["menu"], position, p["apply_path"]
            page.stamp(actor)
            page.save()
        else:
            page = services.create_page(
                actor=actor,
                slug=p["slug"],
                kind=p["kind"],
                **{
                    k: p[k]
                    for k in (
                        "title_bn", "title_en", "summary_bn", "summary_en", "colour", "icon",
                        "menu", "apply_path",
                    )
                },
            )  # fmt: skip
            page.position = position
            page.save(update_fields=["position"])
        for b in p["blocks"]:
            services.add_block(actor=actor, page=page, block_type=b["type"], data=b["data"])
            blocks += 1
    for n in content["notices"]:
        services.create_notice(
            actor=actor,
            on_date=date.fromisoformat(n["on_date"]),
            title_bn=n["title_bn"],
            title_en=n["title_en"],
            is_new=n["is_new"],
        )
    services.publish(actor=actor, note="First version (the mockup's content)")
    selectors.invalidate()
    return {"pages": len(content["pages"]), "blocks": blocks, "notices": len(content["notices"])}
