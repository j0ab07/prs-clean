import django.core.validators
import django.db.models.deletion
import prs.fields
from django.db import migrations, models


def refuse_old_data(apps, schema_editor):
    """Old rows hold one-way hashes of IDs and licences, which cannot be turned into encrypted values."""
    if apps.get_model('prs', 'Individual').objects.exists() or apps.get_model('prs', 'Merchant').objects.exists():
        raise RuntimeError(
            'This database was made by an older version that stored IDs as one-way hashes, so it cannot be '
            'upgraded. Rename or delete db.sqlite3 and run "python manage.py migrate" again.'
        )


class Migration(migrations.Migration):

    dependencies = [
        ('prs', '0011_rename_merchant_userprofile_merchant_id'),
    ]

    operations = [
        migrations.RunPython(refuse_old_data, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='individual', name='national_identifier',
            field=prs.fields.EncryptedCharField(max_length=255, validators=[django.core.validators.MaxLengthValidator(50)]),
        ),
        migrations.AddField(
            model_name='individual', name='identifier_lookup',
            field=models.CharField(default='', editable=False, max_length=64, unique=True), preserve_default=False,
        ),
        migrations.AlterField(
            model_name='merchant', name='business_license',
            field=prs.fields.EncryptedCharField(max_length=255, validators=[django.core.validators.MaxLengthValidator(50)]),
        ),
        migrations.AddField(
            model_name='merchant', name='license_lookup',
            field=models.CharField(default='', editable=False, max_length=64, unique=True), preserve_default=False,
        ),
        migrations.AlterField(
            model_name='governmentofficial', name='role',
            field=models.CharField(choices=[('government', 'Government'), ('merchant', 'Merchant')], max_length=50),
        ),
        migrations.AlterField(
            model_name='criticalitem', name='purchase_limit',
            field=models.PositiveIntegerField(validators=[django.core.validators.MinValueValidator(1)]),
        ),
        migrations.AlterField(
            model_name='criticalitem', name='limit_period',
            field=models.CharField(choices=[('daily', 'Daily'), ('weekly', 'Weekly')], max_length=20),
        ),
        migrations.AlterField(
            model_name='criticalitem', name='allowed_purchase_day',
            field=models.CharField(blank=True, choices=[
                ('Monday', 'Monday'), ('Tuesday', 'Tuesday'), ('Wednesday', 'Wednesday'), ('Thursday', 'Thursday'),
                ('Friday', 'Friday'), ('Saturday', 'Saturday'), ('Sunday', 'Sunday')], max_length=20, null=True),
        ),
        migrations.AlterField(
            model_name='merchantstock', name='stock_level', field=models.PositiveIntegerField(),
        ),
        migrations.AddConstraint(
            model_name='merchantstock',
            constraint=models.UniqueConstraint(fields=('merchant', 'item'), name='one_stock_row_per_item'),
        ),
        migrations.AlterField(
            model_name='purchase', name='quantity',
            field=models.PositiveIntegerField(validators=[django.core.validators.MinValueValidator(1)]),
        ),
        migrations.AlterField(
            model_name='vaccinationrecord', name='dose_number',
            field=models.PositiveIntegerField(validators=[django.core.validators.MinValueValidator(1)]),
        ),
        migrations.AlterField(
            model_name='vaccinationrecord', name='status',
            field=models.CharField(choices=[('Completed', 'Completed'), ('Pending', 'Pending')], default='Completed', max_length=20),
        ),
        migrations.AlterField(
            model_name='accesslog', name='official',
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='access_logs', to='prs.governmentofficial'),
        ),
        migrations.AddField(
            model_name='accesslog', name='official_username',
            field=models.CharField(default='', editable=False, max_length=150), preserve_default=False,
        ),
    ]
