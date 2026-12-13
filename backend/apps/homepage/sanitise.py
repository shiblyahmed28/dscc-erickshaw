"""Rich text for a Text block: an allowlist, nothing else (X10.8, ADR-X119).

The editor may use paragraphs, line breaks, bold, italic, two headings, lists and links. Everything
else is dropped (scripts and styles with their content), attributes are dropped except a safe
``href`` on a link, and the output is built from escaped text only, so it is safe to put in a page
as HTML. Standard library only.
"""

import re
from html import escape
from html.parser import HTMLParser

ALLOWED = {"p", "br", "b", "strong", "i", "em", "ul", "ol", "li", "h3", "h4", "a"}
VOID = {"br"}
DROP_WITH_CONTENT = {"script", "style", "iframe", "object", "embed", "template", "noscript"}
_SAFE_HREF = re.compile(r"^(https?://|/|\./|\.\./|#|mailto:|tel:)", re.IGNORECASE)
_RELATIVE = re.compile(r"^[A-Za-z0-9_\-./?=&%#]+$")


def safe_href(value: str) -> str:
    """The link target when it is harmless, else an empty string."""
    value = (value or "").strip()
    if not value or any(ord(c) < 32 for c in value) or "\\" in value or value.startswith("//"):
        return ""  # a backslash or "//" makes a browser read a path as another site
    if _SAFE_HREF.match(value):
        return value
    if ":" not in value.split("/")[0] and _RELATIVE.match(value):
        return value  # a relative path such as ``citizen/``
    return ""


class _Clean(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.open: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in DROP_WITH_CONTENT:
            self.skip += 1
            return
        if self.skip or tag not in ALLOWED:
            return
        if tag == "a":
            href = safe_href(dict(attrs).get("href") or "")
            if not href:
                return
            self.out.append(f'<a href="{escape(href, quote=True)}" rel="noopener">')
        elif tag in VOID:
            self.out.append(f"<{tag}>")
            return
        else:
            self.out.append(f"<{tag}>")
        self.open.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in DROP_WITH_CONTENT:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip or tag not in ALLOWED or tag in VOID or tag not in self.open:
            return
        while self.open:  # close anything left open inside it, so the tags stay balanced
            top = self.open.pop()
            self.out.append(f"</{top}>")
            if top == tag:
                break

    def handle_data(self, data: str) -> None:
        if not self.skip:
            self.out.append(escape(data, quote=False))

    def close(self) -> None:
        super().close()
        while self.open:
            self.out.append(f"</{self.open.pop()}>")


def clean_html(raw: str) -> str:
    parser = _Clean()
    parser.feed(str(raw or ""))
    parser.close()
    return "".join(parser.out).strip()
