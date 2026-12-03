"""Manufacturer module masters (X5.1).

``Speedometer``: the speedometers BUET has approved (Rule 5(3): every e-rickshaw carries one). A
manufacturer application picks one of them; it is never typed. A master: switched off with
``is_active``, never deleted.
"""

from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Upper

from apps.core.models import MasterModel


class Speedometer(MasterModel):
    maker = models.CharField(max_length=150)
    model_name = models.CharField(max_length=100)
    buet_approval_no = models.CharField(max_length=80)
    buet_approved_on = models.DateField()
    valid_until = models.DateField()
    certificate = models.ForeignKey("core.File", on_delete=models.PROTECT, related_name="+")

    class Meta:
        db_table = "manufacturing_speedometer"
        ordering = ["maker", "model_name", "buet_approval_no"]
        constraints = [
            models.UniqueConstraint(
                Upper("buet_approval_no"), name="manufacturing_speedometer_approval_uniq"
            ),
            models.CheckConstraint(
                condition=Q(valid_until__gte=F("buet_approved_on")),
                name="manufacturing_speedometer_valid_range",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.maker} {self.model_name} ({self.buet_approval_no})"
