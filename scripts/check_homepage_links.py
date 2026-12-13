#!/usr/bin/env python3
"""Check the public homepage (H1).

The checks are the ones the homepage must pass on its own, without a browser:

1. every relative link and asset in every HTML file resolves to a file that exists;
2. every ``data-i18n`` key is present in **both** ``bn.json`` and ``en.json`` (and the two files
   have the same keys);
3. every image has an ``alt`` attribute;
4. every anchor that points at a page of the site has a target that exists on that page;
5. no secret-looking value is committed in the homepage.

Run it from the repository root:

    python3 scripts/check_homepage_links.py

It exits 0 when everything is in order and 1 when something is wrong, so it can be used in CI.
"""

from __future__ import annotations

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOMEPAGE = ROOT / "homepage"
CONTENT = HOMEPAGE / "content"

#: A key that looks like a secret: the homepage must never hold one (H1 §5).
SECRET_PATTERN = re.compile(
    r"(api[_-]?key|secret|password|passwd|token|private[_-]?key)\s*[:=]\s*[\"']?[A-Za-z0-9/+_-]{8,}",
    re.IGNORECASE,
)


class PageParser(HTMLParser):
    """Collect the links, the assets, the i18n keys and the anchors of one page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[str] = []
        self.assets: list[str] = []
        self.i18n: list[str] = []
        self.anchors: dict[str, set[str]] = {}
        self.images_without_alt: list[str] = []
        self._open_stack: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {name: (value or "") for name, value in attrs}
        self._open_stack.append(tag)

        if tag == "a" and "href" in values:
            self.links.append(values["href"])
        if tag in {"img", "script", "link"}:
            source = values.get("src") or values.get("href")
            if source:
                self.assets.append(source)
        if tag == "img" and "alt" not in values:
            self.images_without_alt.append(values.get("src", "?"))
        if "data-i18n" in values:
            self.i18n.append(values["data-i18n"])

        # The ids of the page, so an anchor link can be checked.
        if "id" in values:
            self.anchors.setdefault("ids", set()).add(values["id"])

    def handle_endtag(self, tag: str) -> None:
        if self._open_stack and self._open_stack[-1] == tag:
            self._open_stack.pop()


def collect_keys(obj: object, prefix: str = "") -> set[str]:
    """Every dotted key of a nested JSON object."""
    keys: set[str] = set()
    if isinstance(obj, dict):
        for name, value in obj.items():
            path = f"{prefix}.{name}" if prefix else name
            keys.add(path)
            keys |= collect_keys(value, path)
    return keys


def page_files() -> list[Path]:
    return sorted(HOMEPAGE.rglob("*.html"))


def check(problems: list[str]) -> None:
    if not HOMEPAGE.is_dir():
        problems.append(f"the homepage folder is missing: {HOMEPAGE}")
        return

    pages = page_files()
    if not pages:
        problems.append("the homepage has no HTML file")
        return

    # ---- the i18n keys: the same in both languages
    bn_path = CONTENT / "bn.json"
    en_path = CONTENT / "en.json"
    if not bn_path.exists() or not en_path.exists():
        problems.append("content/bn.json and content/en.json must both exist")
        bn_keys: set[str] = set()
        en_keys: set[str] = set()
    else:
        bn_keys = collect_keys(json.loads(bn_path.read_text(encoding="utf-8")))
        en_keys = collect_keys(json.loads(en_path.read_text(encoding="utf-8")))
        for key in sorted(bn_keys - en_keys):
            problems.append(f"the key '{key}' is in bn.json but not in en.json")
        for key in sorted(en_keys - bn_keys):
            problems.append(f"the key '{key}' is in en.json but not in bn.json")

    used_keys: set[str] = set()
    parsed: dict[Path, PageParser] = {}

    for page in pages:
        parser = PageParser()
        parser.feed(page.read_text(encoding="utf-8"))
        parsed[page] = parser
        used_keys |= set(parser.i18n)

        # the data-i18n keys must exist in both languages
        for key in parser.i18n:
            if key not in bn_keys:
                problems.append(f"{page.relative_to(ROOT)}: the key '{key}' is not in bn.json")
            if key not in en_keys:
                problems.append(f"{page.relative_to(ROOT)}: the key '{key}' is not in en.json")

        # every image needs an alt
        for source in parser.images_without_alt:
            problems.append(f"{page.relative_to(ROOT)}: the image '{source}' has no alt attribute")

    # ---- the keys the scripts ask for with t("...") (X10.8: the shell is drawn by js/app.js)
    for script in sorted((HOMEPAGE / "js").glob("*.js")):
        text = script.read_text(encoding="utf-8")
        for key in sorted(set(re.findall(r"\bt\(\"([a-z][A-Za-z0-9_.]*)\"\)", text))):
            used_keys.add(key)
            if key not in bn_keys or key not in en_keys:
                problems.append(f"{script.relative_to(ROOT)}: the key '{key}' is not in both bn.json and en.json")

    # ---- the links and the assets resolve
    for page, parser in parsed.items():
        base = page.parent
        for href in parser.links + parser.assets:
            if not href or href.startswith(("http://", "https://", "mailto:", "tel:", "#", "data:")):
                continue
            # ``config.js`` is **generated** when the container starts (10-homepage-config.sh), so
            # it has no file in the repository; its template does.
            if href.lstrip("./") == "config.js":
                if not (HOMEPAGE / "config.template.js").exists():
                    problems.append(
                        f"{page.relative_to(ROOT)}: config.js is generated, but config.template.js is missing"
                    )
                continue
            target, _, fragment = href.partition("#")
            if not target:
                # an anchor on the same page
                if fragment and fragment not in parser.anchors.get("ids", set()):
                    problems.append(
                        f"{page.relative_to(ROOT)}: the anchor '#{fragment}' has no target on the page"
                    )
                continue
            resolved = (base / target).resolve()
            if not resolved.exists():
                problems.append(f"{page.relative_to(ROOT)}: the link '{href}' does not resolve")
                continue
            if fragment and resolved.suffix == ".html":
                target_parser = parsed.get(resolved)
                if target_parser is not None and fragment not in target_parser.anchors.get("ids", set()):
                    problems.append(
                        f"{page.relative_to(ROOT)}: the anchor '{href}' has no target on the page"
                    )

    # ---- no secret in the homepage
    for path in sorted(HOMEPAGE.rglob("*")):
        if not path.is_file() or path.suffix in {".woff2", ".png", ".jpg"}:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        found = SECRET_PATTERN.search(text)
        if found:
            problems.append(f"{path.relative_to(ROOT)}: something that looks like a secret ({found.group(0)[:40]})")

    print(f"the homepage: {len(pages)} page(s), {len(used_keys)} translation key(s) used")
    if problems:
        print(f"\n{len(problems)} problem(s):")
        for problem in problems:
            print(f"  - {problem}")
        sys.exit(1)
    print("everything is in order")


if __name__ == "__main__":
    found: list[str] = []
    check(found)
