"""The seeded Bangla name of the battery offence read "approved without battery
use"; it now says "battery use without approval". Only the untouched seeded text is corrected: a name an administrator has edited stays as it is."""

from django.db import migrations

# the letter in "ছাড়া" is stored either as one code point (the seed) or as letter + nukta
WORDS = ("ছা\u09dcা", "ছা\u09a1\u09bcা")
PAIRS = [(f"অনুমোদিত {w} ব্যাটারি ব্যবহার", f"অনুমোদন {w} ব্যাটারি ব্যবহার") for w in WORDS]


def _rename(apps, pairs):
    EnfOffenceType = apps.get_model("enforcement", "EnfOffenceType")
    for old, new in pairs:
        EnfOffenceType.objects.filter(offence_code="R19-BATTERY", title_bn=old).update(title_bn=new)
        EnfOffenceType.objects.filter(
            offence_code="R19-BATTERY", description_bn=f"{old} — Rule 19 offence."
        ).update(description_bn=f"{new} — Rule 19 offence.")


def forwards(apps, schema_editor):
    _rename(apps, PAIRS)


def backwards(apps, schema_editor):
    _rename(apps, [(new, old) for old, new in PAIRS])


class Migration(migrations.Migration):
    dependencies = [("enforcement", "0011_battery_offence_spelling")]
    operations = [migrations.RunPython(forwards, backwards)]
