from django.db import migrations

# One owner per vehicle at a time, one primary garage per vehicle at a time, one driver per
# vehicle+shift and one vehicle per driver+shift (DATABASE.md §7). Raw SQL with reverse SQL
# (AGENTS.md §6); btree_gist (core/0001) gives `=` on uuid and varchar columns. FULL versus
# DAY/NIGHT is checked in the service (it needs the shift-overlap rule).

CONSTRAINTS = [
    (
        "fleet_vehicleownership",
        "fleet_ownership_no_overlap",
        "EXCLUDE USING gist (vehicle_id WITH =, period WITH &&)",
    ),
    (
        "fleet_vehiclegarage",
        "fleet_primary_garage_no_overlap",
        "EXCLUDE USING gist (vehicle_id WITH =, period WITH &&) WHERE (is_primary)",
    ),
    (
        "fleet_driverassignment",
        "fleet_assignment_vehicle_shift_no_overlap",
        "EXCLUDE USING gist (vehicle_id WITH =, shift WITH =, period WITH &&)",
    ),
    (
        "fleet_driverassignment",
        "fleet_assignment_driver_shift_no_overlap",
        "EXCLUDE USING gist (driver_person_id WITH =, shift WITH =, period WITH &&)",
    ),
]


class Migration(migrations.Migration):
    dependencies = [("fleet", "0002_fleet_relations")]

    operations = [
        migrations.RunSQL(
            sql=f"ALTER TABLE {table} ADD CONSTRAINT {name} {definition};",
            reverse_sql=f"ALTER TABLE {table} DROP CONSTRAINT {name};",
        )
        for table, name, definition in CONSTRAINTS
    ]
