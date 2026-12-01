"""X1.4: the OWNER_INFO_CHANGE fee is retired (replaced by the W8.1 OWNER_CHANGE service fee).
Its versions are switched off; rows and old invoices stay. Reversible: the rows go back on."""

from django.db import migrations

BN = "বাতিল ফি: পুরনো ইনভয়েস দেখার জন্য রাখা হয়েছে (W8.1-এর মালিকের তথ্য পরিবর্তন ফি এর জায়গায়)।"
EN = "Retired fee: kept so old invoices stay readable (replaced by the W8.1 owner data change fee)."


def _rows(apps):
    return apps.get_model("finance", "FeeType").objects.filter(code="OWNER_INFO_CHANGE")


def retire(apps, schema_editor):
    _rows(apps).update(is_active=False, note_bn=BN, note_en=EN)


def restore(apps, schema_editor):
    _rows(apps).update(is_active=True, note_bn="", note_en="")


class Migration(migrations.Migration):
    dependencies = [("finance", "0017_x13_fine_vat_off")]
    operations = [migrations.RunPython(retire, restore)]
