"""``manage.py tag_sim``: make fake tags and tap them (X13.1; development and the demo only).

    manage.py tag_sim batch --kind CHASSIS_CHIP --count 5   # a received batch of simulated chips
    manage.py tag_sim list [--kind K]
    manage.py tag_sim tap <uid> [--bad wrong_cmac|replay|backwards|tamper_open|jump|unknown_uid
                                    |foreign_key] [--verify]
    manage.py tag_sim read <tid> [--bad wrong_answer|no_tam|replay|unknown] [--verify]

It writes to the **development database** (like ``simulate-application``) and refuses to run unless
``TAG_SIMULATOR_ENABLED`` is on. ``--verify`` runs the verification engine and prints what an
officer would see; the check is recorded like any other.
"""

from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.core.exceptions import BusinessRuleError
from apps.tags import simulator, verification
from apps.tags.enums import TagKind
from apps.tags.models import Tag


class Command(BaseCommand):
    help = "Make fake tags with the test keys and tap them (development and the demo only)."

    def add_arguments(self, parser: Any) -> None:
        sub = parser.add_subparsers(dest="action", required=True)
        batch = sub.add_parser("batch", help="make a batch of simulated tags")
        batch.add_argument("--kind", default=TagKind.CHASSIS_CHIP, choices=TagKind.values)
        batch.add_argument("--count", type=int, default=3)
        lst = sub.add_parser("list", help="list simulated tags")
        lst.add_argument("--kind", choices=TagKind.values)
        for name in ("tap", "read"):
            one = sub.add_parser(name, help=f"{name} a simulated tag")
            one.add_argument("uid")
            one.add_argument(
                "--bad", choices=simulator.BAD_TAPS if name == "tap" else simulator.BAD_READS
            )
            one.add_argument("--verify", action="store_true", help="check it with the engine")

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            simulator.require_enabled()
            getattr(self, f"_{options['action']}")(options)
        except BusinessRuleError as exc:
            raise CommandError(exc.message_en) from exc

    def _batch(self, options: dict[str, Any]) -> None:
        batch = simulator.make_batch(actor=None, kind=options["kind"], quantity=options["count"])
        self.stdout.write(f"{batch.batch_no} {batch.kind} x{batch.quantity} ({batch.status})")
        for tag in batch.tags.order_by("uid"):
            self.stdout.write(f"  {tag.uid}")

    def _list(self, options: dict[str, Any]) -> None:
        rows = (
            Tag.objects.filter(batch__simulated=True)
            .select_related("batch")
            .order_by("-created_at")
        )
        if options["kind"]:
            rows = rows.filter(kind=options["kind"])
        for tag in rows[:100]:
            self.stdout.write(f"{tag.uid}  {tag.kind}  {tag.status}  counter={tag.sim_counter}")

    def _find(self, uid: str) -> Tag:
        tag = (
            Tag.objects.select_related("batch")
            .filter(uid=uid.upper(), batch__simulated=True)
            .first()
        )
        if tag is None:
            raise CommandError("no simulated tag with this UID (see: tag_sim list)")
        return tag

    def _tap(self, options: dict[str, Any]) -> None:
        tag = self._find(options["uid"])
        url = simulator.tap(tag, bad=options["bad"])
        self.stdout.write(url)
        if options["verify"]:
            self._show(verification.verify_nfc(url, place="tag_sim"))

    def _read(self, options: dict[str, Any]) -> None:
        tag = self._find(options["uid"])
        read = simulator.read(tag, bad=options["bad"])
        self.stdout.write(f"tid={read.tid} epc={read.epc} tam1={'yes' if read.response else 'no'}")
        if options["verify"]:
            self._show(verification.verify_uhf(read, place="tag_sim"))

    def _show(self, check: verification.TagCheck) -> None:
        view = check.officer_view()
        style = self.style.SUCCESS if check.ok else self.style.ERROR
        self.stdout.write(style(f"{view['outcome']} {view['reason']}".strip()))
        for key in (
            "uid",
            "authentic",
            "counter",
            "counter_ok",
            "tamper",
            "match",
            "flags",
            "blocked",
        ):
            self.stdout.write(f"  {key}: {view[key]}")
