from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("deliveries", "0002_deliverylocation"),
    ]

    operations = [
        migrations.AlterField(
            model_name="deliverylocation",
            name="latitude",
            field=models.DecimalField(decimal_places=8, max_digits=12),
        ),
        migrations.AlterField(
            model_name="deliverylocation",
            name="longitude",
            field=models.DecimalField(decimal_places=8, max_digits=12),
        ),
    ]
