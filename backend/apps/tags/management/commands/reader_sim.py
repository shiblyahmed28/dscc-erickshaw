"""``manage.py reader_sim``: replay reads from a simulated UHF reader (X13.4; development and the
demo only).

    manage.py reader_sim make-reader --code sim-gate --kind FIXED --lat 23.71 --lon 90.40
    manage.py reader_sim send --reader sim-gate --plates     # read every bound simulated plate
    manage.py reader_sim send --reader sim-gate --tag <TID> [--minutes-ago 10]
        [--bad wrong_answer|no_tam|replay|unknown] [--lat 23.8 --lon 90.5]

The reads go through the real endpoint (signature, rules, watch events) without a network. The
command refuses to run unless ``TAG_SIMULATOR_ENABLED`` is on, writes to the **development
database**, and never prints a credential. To replay a clone by distance, send the same tag from
two readers (or two places) a few minutes apart.
"""

from datetime import timedelta
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.core.exceptions import BusinessRuleError
from apps.iam.models import Organisation
from apps.tags import readers, simulator
from apps.tags.enums import BoundType, ReaderKind, TagKind
from apps.tags.models import Reader, Tag


class Command(BaseCommand):
    help = "Send simulated UHF reads through the reader endpoint (development and the demo only)."

    def add_arguments(self, parser: Any) -> None:
        sub = parser.add_subparsers(dest="action", required=True)
        make = sub.add_parser("make-reader", help="register a simulated reader")
        make.add_argument("--code", required=True)
        make.add_argument("--kind", default=ReaderKind.HANDHELD, choices=ReaderKind.values)
        make.add_argument("--lat", type=float)
        make.add_argument("--lon", type=float)
        make.add_argument("--org", default="POLICE", choices=["POLICE", "DSCC"])
        send = sub.add_parser("send", help="send reads")
        send.add_argument("--reader", required=True)
        send.add_argument("--tag", action="append", default=[], help="a tag's TID (repeatable)")
        send.add_argument("--plates", action="store_true", help="every bound simulated plate tag")
        send.add_argument("--bad", choices=simulator.BAD_READS)
        send.add_argument("--minutes-ago", type=float, default=0.0)
        send.add_argument("--lat", type=float)
        send.add_argument("--lon", type=float)

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            simulator.require_enabled()
            getattr(self, "_" + options["action"].replace("-", "_"))(options)
        except BusinessRuleError as exc:
            raise CommandError(exc.message_en) from exc

    def _make_reader(self, options: dict[str, Any]) -> None:
        org = Organisation.objects.filter(kind=options["org"]).order_by("code").first()
        if org is None:
            raise CommandError("no organisation of that kind (run: make seed)")
        reader, _credential = readers.create_reader(
            actor=None,
            code=options["code"],
            name=f"Simulated reader {options['code']}",
            kind=options["kind"],
            organisation=org,
            latitude=options["lat"],
            longitude=options["lon"],
        )
        self.stdout.write(f"reader {reader.code} ({reader.kind}) made; the credential is not shown")

    def _send(self, options: dict[str, Any]) -> None:
        reader = Reader.objects.filter(code=options["reader"].lower()).first()
        if reader is None:
            raise CommandError("no reader with this code (see: reader_sim make-reader)")
        tags = Tag.objects.select_related("batch").filter(
            batch__simulated=True, kind__in=(TagKind.PLATE_UHF, TagKind.BODY_UHF)
        )
        chosen = list(tags.filter(uid__in=[u.upper() for u in options["tag"]]))
        if options["plates"]:
            chosen += list(tags.filter(bound_type__in=[BoundType.PLATE, BoundType.BODY]))
        if not chosen:
            raise CommandError("no simulated UHF tag chosen (use --tag or --plates)")
        at = timezone.now() - timedelta(minutes=options["minutes_ago"])
        items = [
            simulator.read_item(
                tag, bad=options["bad"], at=at, latitude=options["lat"], longitude=options["lon"]
            )
            for tag in dict.fromkeys(chosen)
        ]
        response = simulator.send(reader, items)
        self.stdout.write(f"{response.status_code} {response.data}")
