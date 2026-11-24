from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from .matching import normalise_nid


def validate_nid(value: str) -> None:
    nid = normalise_nid(value)
    if len(nid) not in (10, 13, 17):
        raise ValidationError("An NID has 10, 13 or 17 digits.")
    if not settings.ALLOW_ANY_NID and not nid.startswith("999"):
        raise ValidationError(
            "Synthetic data only: the NID must start with 999. Never load real people's data."
        )


class NidRecord(models.Model):
    class Gender(models.TextChoices):
        MALE = "MALE", "Male"
        FEMALE = "FEMALE", "Female"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        BLOCKED = "BLOCKED", "Blocked"

    nid = models.CharField(max_length=17, unique=True, validators=[validate_nid])
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150, blank=True)
    father_name_bn = models.CharField(max_length=150, blank=True)
    father_name_en = models.CharField(max_length=150, blank=True)
    mother_name_bn = models.CharField(max_length=150, blank=True)
    mother_name_en = models.CharField(max_length=150, blank=True)
    date_of_birth = models.DateField()
    gender = models.CharField(max_length=6, choices=Gender.choices, default=Gender.MALE)
    present_address = models.TextField(blank=True)
    permanent_address = models.TextField(blank=True)
    status = models.CharField(
        max_length=7, choices=Status.choices, default=Status.ACTIVE
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    # no photo, by decision R-D8

    class Meta:
        ordering = ["nid"]

    def clean(self) -> None:
        self.nid = normalise_nid(self.nid)

    def save(self, *args, **kwargs) -> None:
        self.nid = normalise_nid(self.nid)
        validate_nid(self.nid)  # the synthetic-data rule holds for every way of saving
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.nid} {self.name_en or self.name_bn}"
