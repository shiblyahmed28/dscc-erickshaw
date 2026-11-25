# W1.2: core_setting becomes a versioned table; existing rows are version 1 from 2026-01-01.
# The exclusion constraint (no two versions of one code overlap) is raw SQL like core/0003.

import datetime
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0010_w02_retire_rules'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterModelOptions(
            name='setting',
            options={'ordering': ['group', 'code', 'effective_from']},
        ),
        migrations.AddField(
            model_name='setting',
            name='effective_from',
            field=models.DateField(default=datetime.date(2026, 1, 1)),
        ),
        migrations.AddField(
            model_name='setting',
            name='effective_to',
            field=models.DateField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='setting',
            name='owner_org',
            field=models.CharField(choices=[('DSCC', 'DSCC'), ('POLICE', 'Police'), ('SYSTEM', 'System')], default='DSCC', max_length=8),
        ),
        migrations.AddField(
            model_name='setting',
            name='reason',
            field=models.TextField(blank=True),
        ),
        migrations.AlterField(
            model_name='setting',
            name='code',
            field=models.CharField(max_length=64),
        ),
        migrations.AddConstraint(
            model_name='setting',
            constraint=models.UniqueConstraint(fields=('code', 'effective_from'), name='core_setting_start_uniq'),
        ),
        migrations.AddConstraint(
            model_name='setting',
            constraint=models.CheckConstraint(condition=models.Q(('effective_to__isnull', True), ('effective_to__gt', models.F('effective_from')), _connector='OR'), name='core_setting_period_valid'),
        ),
        migrations.RunSQL(
            sql="""
                ALTER TABLE core_setting ADD CONSTRAINT core_setting_no_overlap
                EXCLUDE USING gist (code WITH =, daterange(effective_from, effective_to, '[)') WITH &&);
            """,
            reverse_sql="ALTER TABLE core_setting DROP CONSTRAINT core_setting_no_overlap;",
        ),
    ]
