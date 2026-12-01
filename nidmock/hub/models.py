"""The mock national NID hub (X2.6): each city corporation reports, per NID hash and kind, how
many it holds; any city can ask the totals of one hash. The hub never sees a NID or a name: only
the HMAC hash every city computes with the shared national pepper."""

import hashlib
import hmac

from django.core.validators import RegexValidator
from django.db import models

KINDS = ("ERICKSHAW", "DRIVING", "GARAGE", "CHARGING", "MANUFACTURER")
HASH_RE = r"^[0-9a-f]{64}$"


def key_digest(raw: str) -> str:
    """The stored form of a city's API key (the key itself is never stored)."""
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class City(models.Model):
    code = models.CharField(
        max_length=10,
        unique=True,
        validators=[RegexValidator(r"^[A-Z][A-Z0-9]{1,9}$", "Capital letters and digits.")],
    )
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    api_key_hash = models.CharField(max_length=64, blank=True, editable=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]
        verbose_name_plural = "cities"

    def set_key(self, raw: str) -> None:
        self.api_key_hash = key_digest(raw) if raw else ""

    def key_matches(self, raw: str) -> bool:
        return bool(self.api_key_hash) and hmac.compare_digest(
            self.api_key_hash, key_digest(raw)
        )

    def __str__(self) -> str:
        return self.code


class Count(models.Model):
    city = models.ForeignKey(City, on_delete=models.CASCADE, related_name="counts")
    nid_hash = models.CharField(
        max_length=64, db_index=True, validators=[RegexValidator(HASH_RE)]
    )
    kind = models.CharField(max_length=12, choices=[(k, k) for k in KINDS])
    count = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["city", "nid_hash", "kind"], name="hub_one_count_per_city_hash_kind"
            )
        ]

    def __str__(self) -> str:
        return f"{self.city_id} {self.kind} {self.nid_hash[:12]}… = {self.count}"
