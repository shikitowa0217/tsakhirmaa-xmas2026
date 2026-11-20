import datetime

from django.db import migrations


def forwards(apps, schema_editor):
    apps.get_model("events", "Event").objects.filter(slug="xmas2026").update(date=datetime.date(2027, 1, 17))


def backwards(apps, schema_editor):
    apps.get_model("events", "Event").objects.filter(slug="xmas2026").update(date=datetime.date(2026, 12, 20))


class Migration(migrations.Migration):
    dependencies = [("events", "0009_event_name_date")]
    operations = [migrations.RunPython(forwards, backwards)]
