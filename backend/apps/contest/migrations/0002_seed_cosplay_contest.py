from django.db import migrations


def seed(apps, schema_editor):
    Event = apps.get_model("events", "Event")
    Contest = apps.get_model("contest", "Contest")
    event = Event.objects.filter(slug="xmas2026").first()
    if event:
        # Хураамж шийдэгдээгүй тул бүртгэл хаалттай үүснэ — админаас хураамжаа тавиад нээнэ.
        Contest.objects.get_or_create(
            event=event, slug="cosplay",
            defaults={"name": "Багийн косплей тэмцээн", "form_type": "cosplay_team", "fee": 0, "registration_open": False},
        )


class Migration(migrations.Migration):
    dependencies = [("contest", "0001_initial"), ("events", "0002_seed_xmas2026")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
