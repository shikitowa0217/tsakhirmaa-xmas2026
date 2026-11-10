import datetime

from django.db import migrations


def seed(apps, schema_editor):
    Event = apps.get_model("events", "Event")
    Event.objects.get_or_create(
        slug="xmas2026",
        defaults={
            "name": "Cosplay Xmas 2026",
            "date": datetime.date(2026, 12, 19),
            "start_time": datetime.time(12, 0),
            "end_time": datetime.time(18, 0),
            "venue": "Evento Ballroom",
        },
    )


class Migration(migrations.Migration):
    dependencies = [("events", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
