"""X4.2: the single vehicle, driver and owner of an accident are gone; 0009 copied them into
``EnfAccidentVehicle``."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("enforcement", "0009_x42_accident_data")]

    operations = [
        migrations.RemoveIndex(
            model_name='enfaccident',
            name='enf_accident_vehicle_date',
        ),
        migrations.RemoveIndex(
            model_name='enfaccident',
            name='enf_accident_driver_date',
        ),
        migrations.RemoveIndex(
            model_name='enfaccident',
            name='enf_accident_owner_date',
        ),
        migrations.RemoveField(
            model_name='enfaccident',
            name='driver_profile',
        ),
        migrations.RemoveField(
            model_name='enfaccident',
            name='owner_person',
        ),
        migrations.RemoveField(
            model_name='enfaccident',
            name='vehicle',
        ),
    ]
