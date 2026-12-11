#!/usr/bin/env python3
"""X12.2: the built-in looks the server holds (`apps/core/theme_tokens.DEFAULTS`) must equal the
palettes in `frontend/src/shared/theme/tokens.css`. If they drift, the editor would show one look as
"the default" and the pages would draw another, and the contrast gate would exempt the wrong pair.

Usage: the Makefile pipes `{"classic": {...}, "nothi": {...}, "poth": {...}}` on stdin (the server's
DEFAULTS as JSON); the script reads the CSS itself. Exit 1 and a list of differences on drift."""

import json
import re
import sys
from pathlib import Path

CSS = Path(__file__).resolve().parent.parent / "frontend/src/shared/theme/tokens.css"
BLOCKS = {
    "classic": "html[data-skin='dscc']",
    "nothi": "html[data-ui='nothi']",
    "poth": "html[data-ui='poth']",
}
COLOURS = [
    "bg", "surface", "ink", "muted", "line", "soft", "top", "top-ink", "side", "side-ink",
    "side-active", "brand", "accent", "signal", "signal-ink", "good", "warn", "bad",
]


def expand(colour: str) -> str:
    c = colour.strip().lower()
    return "#" + "".join(ch * 2 for ch in c[1:]) if re.fullmatch(r"#[0-9a-f]{3}", c) else c


def resolve(value: str, found: dict[str, str], depth: int = 0) -> str:
    """`var(--accent)` becomes the value of --accent in the same block (a few levels at most)."""
    ref = re.fullmatch(r"var\(--([a-z0-9-]+)\)", value.strip())
    if ref and depth < 5 and ref.group(1) in found:
        return resolve(found[ref.group(1)], found, depth + 1)
    return value


def block(css: str, selector: str) -> dict[str, str]:
    m = re.search(re.escape(selector) + r"\s*\{(.*?)\}", css, re.S)
    return dict(re.findall(r"--([a-z0-9-]+):\s*([^;]+);", m.group(1))) if m else {}


def main() -> int:
    defaults = json.load(sys.stdin)
    css = CSS.read_text(encoding="utf-8")
    root = block(css, ":root")
    problems: list[str] = []
    for style, selector in BLOCKS.items():
        found = {**root, **block(css, selector)}
        server = defaults[style]
        for key in COLOURS:
            # a key may be a var() of another one (--bad is var(--accent)): follow it
            want = resolve(found[key], found) if key in found else None
            if want is None:
                problems.append(f"{style}: --{key} is not in tokens.css")
            elif expand(want) != server[key].lower():
                problems.append(f"{style}: --{key} is {want} in tokens.css, {server[key]} on the server")
        radius = found.get("radius", "")
        rem = re.fullmatch(r"([0-9.]+)rem", radius.strip())
        px = float(rem.group(1)) * 16 if rem else None
        if style != "classic" and px is not None and round(px) != server["radius"]:
            problems.append(f"{style}: --radius is {radius} in tokens.css, {server['radius']}px on the server")
    for problem in problems:
        print("theme defaults:", problem, file=sys.stderr)
    if not problems:
        print("theme defaults: tokens.css and the server agree")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
