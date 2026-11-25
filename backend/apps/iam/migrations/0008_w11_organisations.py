"""W1.1 (1/3): organisations, role kinds, scope types, rank: schema only."""

import django.db.models.deletion
import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
        ("core", "0010_w02_retire_rules"),
        ("iam", "0007_r21_staff_profile"),
        ("person", "0005_r33_nid_check"),
    ]

    operations = [
        migrations.AddField(
            model_name="role",
            name="is_org_admin",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="role",
            name="organisation_kind",
            field=models.CharField(
                choices=[
                    ("DSCC", "DSCC"),
                    ("POLICE", "Police"),
                    ("MANUFACTURER", "Manufacturer"),
                    ("SYSTEM", "System"),
                ],
                default="DSCC",
                max_length=14,
            ),
        ),
        migrations.AddField(
            model_name="user",
            name="rank_bn",
            field=models.CharField(blank=True, max_length=100),
        ),
        migrations.AddField(
            model_name="user",
            name="rank_en",
            field=models.CharField(blank=True, max_length=100),
        ),
        migrations.AlterField(
            model_name="userrole",
            name="scope_type",
            field=models.CharField(
                choices=[
                    ("ALL", "All of the organisation"),
                    ("OP_ZONE", "Operating zones"),
                    ("WARD", "Wards"),
                    ("OFFICE", "Offices"),
                    ("POLICE_DIVISION", "Police divisions"),
                    ("MANUFACTURER", "Manufacturers"),
                ],
                default="ALL",
                max_length=16,
            ),
        ),
        migrations.CreateModel(
            name="Organisation",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("is_active", models.BooleanField(default=True)),
                ("code", models.CharField(max_length=40, unique=True)),
                (
                    "kind",
                    models.CharField(
                        choices=[
                            ("DSCC", "Dhaka South City Corporation"),
                            ("POLICE", "Bangladesh Police (Traffic)"),
                            ("TREASURY", "Government treasury"),
                            ("MANUFACTURER", "Manufacturer"),
                            ("CITIZEN", "Citizens"),
                        ],
                        max_length=14,
                    ),
                ),
                ("name_bn", models.CharField(max_length=150)),
                ("name_en", models.CharField(max_length=150)),
                ("header_text_bn", models.CharField(blank=True, max_length=200)),
                ("header_text_en", models.CharField(blank=True, max_length=200)),
                (
                    "created_by",
                    models.ForeignKey(
                        blank=True,
                        editable=False,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "logo_file",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="core.file",
                    ),
                ),
                (
                    "parent",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="children",
                        to="iam.organisation",
                    ),
                ),
                (
                    "updated_by",
                    models.ForeignKey(
                        blank=True,
                        editable=False,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "ordering": ["kind", "code"],
            },
        ),
        migrations.AddField(
            model_name="user",
            name="organisation",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="users",
                to="iam.organisation",
            ),
        ),
        migrations.AddIndex(
            model_name="organisation",
            index=models.Index(fields=["kind"], name="iam_org_kind_idx"),
        ),
    ]
