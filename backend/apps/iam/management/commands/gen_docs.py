"""``gen_docs <section> [--check]``: reads the document on stdin; writes it back with the section
regenerated, or with ``--check`` exits 1 when the section on stdin is out of date (X1.5). Used by
``make docs-gen`` and ``make check-docs``."""

import sys
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.iam import docgen


class Command(BaseCommand):
    help = "Regenerate or check a generated section of a document (stdin → stdout)."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("section", choices=sorted(docgen.DOCUMENTS))
        parser.add_argument("--check", action="store_true", help="Fail if the section is stale.")

    def handle(self, *args: Any, **options: Any) -> None:
        section = options["section"]
        current = sys.stdin.read()
        try:
            fresh = docgen.splice(current, section, docgen.render(section))
        except ValueError as exc:
            raise CommandError(f"{docgen.DOCUMENTS[section]}: {exc}") from exc
        if not options["check"]:
            sys.stdout.write(fresh)
            return
        if fresh != current:
            raise CommandError(
                f"{docgen.DOCUMENTS[section]}: the generated '{section}' section is out of date. "
                "Run `make docs-gen` and commit the result."
            )
        self.stdout.write(f"{docgen.DOCUMENTS[section]}: '{section}' section is up to date")
