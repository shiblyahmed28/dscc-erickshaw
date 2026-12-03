"""W10.1: enforcement offence types, cases and evidence."""

import django.db.models.deletion
import django.utils.timezone
import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        # fixed 2026-11-30 (G5-9, approved by the human): "__latest__" made every later
        # migration of these apps a dependency of this applied one and broke existing databases.
        # These are the versions that existed when this migration was written.
        ("fleet", "0016_w72_handover"),
        ("person", "0008_w92_driver_licence"),
        ("police", "0002_w63_place_location"),
        ("iam", "0012_w72_handover"),
        ("core", "0011_w12_versioned_settings"),
        ("finance", "0015_w81_service_fee_types"),
    ]

    operations = [
        migrations.CreateModel(
            name="EnfOffenceType",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        primary_key=True, default=uuid.uuid4, editable=False
                    ),
                ),
                (
                    "created_at",
                    models.DateTimeField(default=uuid.uuid4),
                ),
                (
                    "updated_at",
                    models.DateTimeField(auto_now=True),
                ),
                (
                    "created_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "updated_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "offence_code",
                    models.CharField(max_length=20, unique=True),
                ),
                (
                    "title_bn",
                    models.CharField(max_length=150),
                ),
                (
                    "title_en",
                    models.CharField(max_length=150),
                ),
                (
                    "description_bn",
                    models.CharField(blank=True, max_length=300),
                ),
                (
                    "description_en",
                    models.CharField(blank=True, max_length=300),
                ),
                (
                    "fine_amount",
                    models.DecimalField(decimal_places=2, max_digits=12),
                ),
                (
                    "is_active",
                    models.BooleanField(default=True),
                ),
            ],
            options={
                "db_table": "enf_offence_type",
                "ordering": ["offence_code"],
            },
        ),
        migrations.CreateModel(
            name="EnfCase",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        primary_key=True, default=uuid.uuid4, editable=False
                    ),
                ),
                (
                    "created_at",
                    models.DateTimeField(default=uuid.uuid4),
                ),
                (
                    "updated_at",
                    models.DateTimeField(auto_now=True),
                ),
                (
                    "created_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "updated_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "case_no",
                    models.CharField(max_length=30, unique=True),
                ),
                (
                    "subject_type",
                    models.CharField(
                        choices=[
                            ("VEHICLE", "Vehicle"),
                            ("DRIVER", "Driver"),
                            ("OWNER", "Owner"),
                        ],
                        max_length=10,
                    ),
                ),
                (
                    "subject_id",
                    models.UUIDField(),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("FILED", "Filed"),
                            ("SETTLED", "Settled"),
                            ("FORWARDED_TO_COURT", "Forwarded to court"),
                            ("WITHDRAWN", "Withdrawn"),
                        ],
                        default="FILED",
                        max_length=20,
                    ),
                ),
                (
                    "fine_amount",
                    models.DecimalField(decimal_places=2, default=0, max_digits=12),
                ),
                (
                    "resolution_note",
                    models.CharField(blank=True, max_length=300),
                ),
                (
                    "filed_at",
                    models.DateTimeField(auto_now_add=True),
                ),
                (
                    "resolved_at",
                    models.DateTimeField(blank=True, null=True),
                ),
                (
                    "offence_type",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="cases",
                        to="enforcement.enfoffencetype",
                    ),
                ),
                (
                    "driver_profile",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="person.driverprofile",
                    ),
                ),
                (
                    "filed_by",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="enf_cases_filed",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "fine_invoice",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="finance.invoice",
                    ),
                ),
                (
                    "owner_person",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="person.person",
                    ),
                ),
                (
                    "police_division",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="enf_cases",
                        to="police.policedivision",
                    ),
                ),
                (
                    "registration",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="fleet.registration",
                    ),
                ),
                (
                    "resolved_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "enf_case",
                "ordering": ["-filed_at"],
                "constraints": [
                    models.CheckConstraint(
                        check=models.Q(models.Q(("fine_amount__gte", 0))),
                        name="enf_case_fine_nonneg",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="EnfEvidence",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        primary_key=True, default=uuid.uuid4, editable=False
                    ),
                ),
                (
                    "created_at",
                    models.DateTimeField(default=uuid.uuid4),
                ),
                (
                    "updated_at",
                    models.DateTimeField(auto_now=True),
                ),
                (
                    "created_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "updated_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "sha256",
                    models.CharField(max_length=64),
                ),
                (
                    "captured_at",
                    models.DateTimeField(),
                ),
                (
                    "description_bn",
                    models.CharField(blank=True, max_length=300),
                ),
                (
                    "description_en",
                    models.CharField(blank=True, max_length=300),
                ),
                (
                    "case",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="evidence",
                        to="enforcement.enfcase",
                    ),
                ),
                (
                    "captured_by",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="enf_evidence_captured",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "file",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="core.file",
                    ),
                ),
            ],
            options={
                "db_table": "enf_evidence",
                "ordering": ["captured_at"],
            },
        ),
        migrations.AddIndex(
            model_name="enfcase",
            index=models.Index(
                fields=["status", "police_division"], name="enf_case_status_div"
            ),
        ),
        migrations.AddIndex(
            model_name="enfcase",
            index=models.Index(
                fields=["subject_type", "subject_id"], name="enf_case_subject"
            ),
        ),
        migrations.AddIndex(
            model_name="enfcase",
            index=models.Index(fields=["filed_by", "filed_at"], name="enf_case_filer"),
        ),
        migrations.AddIndex(
            model_name="enfevidence",
            index=models.Index(fields=["case", "captured_at"], name="enf_evidence_case"),
        ),
    ]
