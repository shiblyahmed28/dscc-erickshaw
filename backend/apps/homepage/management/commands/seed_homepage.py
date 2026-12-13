"""Publish the first homepage version (X10.8). Safe to run again: it does nothing when the
homepage already has pages."""

from typing import Any

from django.core.management.base import BaseCommand

from apps.homepage import seed


class Command(BaseCommand):
    help = "Seed the homepage's first published version (the mockup's content)."

    def handle(self, *args: Any, **options: Any) -> None:
        made = seed.seed()
        if made["pages"]:
            self.stdout.write(
                f"homepage: {made['pages']} pages, {made['blocks']} blocks, "
                f"{made['notices']} notices, published as version 1"
            )
        else:
            self.stdout.write("homepage: already has content, left alone")
