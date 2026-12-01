"""X1.3: the offence's own ``fine_amount`` is gone; amounts live only in ``enf_offence_fine``.
Reversible: going back restores each offence's amount from the version in effect today."""

from decimal import Decimal

from django.db import migrations, models
from django.db.models import Q
from django.utils import timezone


def restore_amounts(apps, schema_editor):
    Offence = apps.get_model("enforcement", "EnfOffenceType")
    Fine = apps.get_model("enforcement", "EnfOffenceFine")
    today = timezone.localdate()
    for offence in Offence.objects.all():
        version = (
            Fine.objects.filter(offence_type=offence, effective_from__lte=today)
            .filter(Q(effective_to__isnull=True) | Q(effective_to__gt=today))
            .order_by("-effective_from")
            .first()
        )
        if version is not None:
            offence.fine_amount = version.fine_amount
            offence.save(update_fields=["fine_amount"])


class Migration(migrations.Migration):
    dependencies = [("enforcement", "0005_x13_offence_fines_data")]

    operations = [
        migrations.AlterField(
            model_name="enfoffencetype",
            name="fine_amount",
            field=models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=12),
        ),
        migrations.RunPython(migrations.RunPython.noop, restore_amounts),
        migrations.RemoveField(model_name="enfoffencetype", name="fine_amount"),
    ]
