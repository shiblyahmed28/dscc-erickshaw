from django.db import migrations


class Migration(migrations.Migration):
    """ADR-X90: the unused outside-licence columns lose their old name; no data is lost."""

    dependencies = [("person", "0008_w92_driver_licence")]

    operations = [
        migrations.RenameField("driverprofile", "brta_licence_no", "other_licence_no"),
        migrations.RenameField("driverprofile", "brta_licence_expiry", "other_licence_expiry"),
    ]
