"""X4.2: each accident's single vehicle, driver and owner become its first involved vehicle, and the
statuses get their accident names. Reversible: the first involved vehicle goes back into the old
columns and the statuses get their old names (CLOSED becomes SETTLED)."""

from django.db import migrations

FORWARD = {
    "FILED": "REPORTED",
    "SETTLED": "CLOSED",
    "WITHDRAWN": "CLOSED",
    "FORWARDED_TO_COURT": "FORWARDED",
}
BACKWARD = {
    "REPORTED": "FILED",
    "UNDER_INVESTIGATION": "FILED",
    "CLOSED": "SETTLED",
    "FORWARDED": "FORWARDED_TO_COURT",
}


def _rename(apps, mapping) -> None:
    accidents = apps.get_model("enforcement", "EnfAccident")
    for old, new in mapping.items():
        accidents.objects.filter(status=old).update(status=new)


def forwards(apps, schema_editor):
    accidents = apps.get_model("enforcement", "EnfAccident")
    involved = apps.get_model("enforcement", "EnfAccidentVehicle")
    for a in accidents.objects.all().iterator():
        if a.vehicle_id or a.driver_profile_id or a.owner_person_id:
            involved.objects.get_or_create(
                accident=a,
                vehicle_id=a.vehicle_id,
                defaults={
                    "driver_profile_id": a.driver_profile_id,
                    "owner_person_id": a.owner_person_id,
                },
            )
    _rename(apps, FORWARD)


def backwards(apps, schema_editor):
    accidents = apps.get_model("enforcement", "EnfAccident")
    involved = apps.get_model("enforcement", "EnfAccidentVehicle")
    for a in accidents.objects.all().iterator():
        first = involved.objects.filter(accident=a).order_by("created_at", "pk").first()
        if first is not None:
            accidents.objects.filter(pk=a.pk).update(
                vehicle_id=first.vehicle_id,
                driver_profile_id=first.driver_profile_id,
                owner_person_id=first.owner_person_id,
            )
    _rename(apps, BACKWARD)


class Migration(migrations.Migration):
    dependencies = [("enforcement", "0008_x42_accident_involvement")]
    operations = [migrations.RunPython(forwards, backwards)]
