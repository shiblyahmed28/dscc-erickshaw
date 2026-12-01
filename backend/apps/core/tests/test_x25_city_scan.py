"""X2.5: no city name is hard-coded in a code path.

Every text that names the city (a PDF heading, an e-mail, an SMS, a message, a notification) comes
from the ``city`` settings (``core.city``). This test reads the source and fails when a Python
string literal (a docstring or a comment is not one) or a template carries the city's name, the
Bangla short name "ডিএসসিসি", or the word DSCC inside a sentence.

What is allowed, and why (``ALLOWED``): seeds and settings defaults hold today's values on purpose;
the IAM registry and the role seeds name the *organisation kind* DSCC (roles, permissions: the
system's own identifiers for the operating corporation, multi-tenancy is out of scope); the geo
files carry real ward and zone names; migrations are history. A bare identifier such as
``"DSCC"`` (an owner, a payee code, a group name) has no space and is not flagged."""

import ast
import re
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[3]
PHRASES = ("Dhaka South", "ঢাকা দক্ষিণ", "ডিএসসিসি")
SENTENCE_DSCC = re.compile(r"\bDSCC\b")

# path (relative to backend/) -> why it may name the city
ALLOWED: dict[str, str] = {
    "apps/core/settings_registry.py": "defaults and labels of the settings (today's values)",
    "apps/iam/registry.py": "names of roles and permissions: the organisation kind DSCC",
    "apps/iam/management/commands/seed_roles.py": "seed of the role names",
    "apps/iam/management/commands/seed_dev_users.py": "dev users (sample data)",
    "apps/iam/management/commands/seed_super_admin.py": "seed of the first administrator",
    "apps/finance/management/commands/seed_fees.py": "seed of fee names and payees",
    "apps/workflow/management/commands/seed_policies.py": "seed of approval step names",
    "apps/compliance/management/commands/seed_inspection_centres.py": "seed (sample centres)",
    "apps/geo/management/commands/seed_geo.py": "seed of zones and wards",
    "apps/geo/management/commands/import_ward_boundaries.py": "import of the official wards",
    "apps/geo/management/commands/trace_wards_from_pdf.py": "a one-off tool for the ward map",
    "apps/geo/tracing.py": "tracing tool for the official zone map (a document of this city)",
    "apps/geo/map_labels.py": "the same tool: the draft it writes names its source map",
    "apps/geo/preview.py": "the same tool: its preview page names the source map",
    "apps/iam/models.py": "default names of the organisation rows (data, editable)",
    "apps/finance/payees.py": "default names of the payee rows (data, editable)",
}
ALLOWED_PARTS = ("/migrations/", "/tests/", "/management/commands/seed_", "/fixtures/")


def _is_label(parent: ast.AST | None) -> bool:
    """``_("Under DSCC verification")``: the English label of an enum value that is named after the
    organisation kind (``OrganisationKind.DSCC``, the state ``UNDER_DSCC_VERIFICATION``). The words
    the applicant reads come from the status texts and the locale files, not from these."""
    return (
        isinstance(parent, ast.Call)
        and isinstance(parent.func, ast.Name)
        and parent.func.id in {"_", "gettext", "gettext_lazy", "ngettext", "pgettext"}
    )


def _is_docstring(node: ast.AST, parent: ast.AST | None) -> bool:
    return (
        isinstance(parent, ast.Expr)
        and isinstance(node, ast.Constant)
        and isinstance(node.value, str)
    )


def _named(text: str) -> bool:
    if any(p in text for p in PHRASES):
        return True
    return bool(SENTENCE_DSCC.search(text)) and " " in text.strip()


def python_hits() -> dict[str, list[int]]:
    found: dict[str, list[int]] = {}
    for path in sorted(BACKEND.glob("**/*.py")):
        rel = path.relative_to(BACKEND).as_posix()
        if (
            rel in ALLOWED
            or any(part in f"/{rel}" for part in ALLOWED_PARTS)
            or rel.startswith(("manage.py", ".venv"))
            or "/site-packages/" in rel
        ):
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError:  # pragma: no cover
            continue
        parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and not _is_docstring(node, parents.get(node))
                and not _is_label(parents.get(node))
                and _named(node.value)
            ):
                found.setdefault(rel, []).append(node.lineno)
    return found


def template_hits() -> dict[str, list[int]]:
    found: dict[str, list[int]] = {}
    for path in sorted((BACKEND / "templates").glob("**/*.html")):
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"(?s)\{#.*?#\}|<!--.*?-->", "", text)  # comments
        lines = [n for n, line in enumerate(text.splitlines(), 1) if _named(line)]
        if lines:
            found[path.relative_to(BACKEND).as_posix()] = lines
    return found


def test_no_code_path_names_the_city():
    hits = {**python_hits(), **template_hits()}
    assert not hits, "a city name is hard-coded (use core.city / the city settings): " + str(hits)
