"""Give the seeded administrators a SAMPLE signature image (development and demos only).

For each address in ``SEED_ADMIN_EMAILS`` (or the project default list) that already exists as a
staff user: draw a generated PNG scribble (not a real signature), store it as that user's
signature, and, where a signatory is not chosen yet, make the first administrator the plate, card
and Mushak-6.3 signatory so a plate or card can be printed straight away. Safe to run again (a user
who already has a signature is left alone unless ``--replace``). Refused when ``DEBUG`` is off
unless ``--force``: a production signature must be a real, scanned one.
"""

import hashlib
import io
import math
import random
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.core import audit, files
from apps.core.enums import AuditAction, FilePurpose
from apps.iam import signatory
from apps.iam.models import StaffProfile, User
from apps.iam.services import profiles

from .seed_admins import emails

WIDTH, HEIGHT = 600, 200
INK = (20, 40, 110, 255)


def draw_signature(seed: str) -> bytes:
    """A transparent PNG with a pen-stroke scribble that is different for each ``seed``."""
    from PIL import Image, ImageDraw

    rnd = random.Random(  # noqa: S311  (a decorative scribble, not a secret)
        int(hashlib.sha256(seed.encode()).hexdigest()[:12], 16)
    )
    scale = 3  # draw large, then shrink for smooth lines
    img = Image.new("RGBA", (WIDTH * scale, HEIGHT * scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    loops = rnd.randint(4, 6)
    phase = rnd.random() * math.tau
    points = []
    for i in range(0, 900):
        t = i / 900
        x = 40 + t * (WIDTH - 80)
        envelope = math.sin(math.pi * t) ** 0.7
        y = HEIGHT / 2 + envelope * (
            48 * math.sin(loops * math.tau * t + phase) + 18 * math.sin(2.3 * loops * math.tau * t)
        )
        points.append((x * scale, y * scale))
    draw.line(points, fill=INK, width=4 * scale, joint="curve")
    underline_y = HEIGHT - 38 + rnd.randint(-6, 6)
    draw.line(
        [(70 * scale, underline_y * scale), ((WIDTH - 60) * scale, (underline_y - 8) * scale)],
        fill=INK,
        width=3 * scale,
    )
    out = img.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    out.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


class Command(BaseCommand):
    help = "Add a generated SAMPLE signature to the seeded administrators (not for production)."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--replace", action="store_true", help="replace an existing signature")
        parser.add_argument("--force", action="store_true", help="allow it when DEBUG is off")

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG and not options["force"]:
            raise CommandError("Sample signatures are for development; use --force to override.")
        done: list[User] = []
        for email in emails():
            user = User.objects.filter(email__iexact=email).first()
            if user is None:
                self.stdout.write(f"skip {email}: no such user (run seed-admins first)")
                continue
            profile = StaffProfile.objects.filter(user=user).first()
            if profile and profile.signature_file_id and not options["replace"]:
                self.stdout.write(f"keep {email}: already has a signature")
                done.append(user)
                continue
            data = draw_signature(email)
            file = files._store(  # the generated PNG goes through the same store and audit
                actor=user,
                data=data,
                name="sample-signature.png",
                mime="image/png",
                extension="png",
                purpose=FilePurpose.STAFF_SIGNATURE,
                app="iam",
                request=None,
            )
            profiles.set_signature(actor=user, user=user, file_id=file.pk)
            audit.record(
                actor=user,
                action=AuditAction.UPDATE,
                entity="iam.staff_profile",
                entity_id=user.pk,
                after={"sample_signature": True},
            )
            done.append(user)
            self.stdout.write(f"signature added for {email}")
        if done:
            self._signatories(done[0])

    def _signatories(self, user: User) -> None:
        current = signatory.current()
        missing = {k: user.pk for k in ("plate", "card", "mushak") if current.get(k) is None}
        if missing:
            signatory.save(actor=user, data=missing)
            self.stdout.write(f"signatory set to {user.email} for: {', '.join(missing)}")
