"""Бичлэгийн файлын хязгаарыг 150MB → 500MB болгоно. Админаас өөр хэмжээ тавьсан хэсэгт хүрэхгүй."""

from django.db import migrations

OLD_MB = 150
NEW_MB = 500


def forwards(apps, schema_editor):
    Contest = apps.get_model("contest", "Contest")
    for contest in Contest.objects.all():
        slots = [
            {**slot, "max_mb": NEW_MB}
            if "video" in slot.get("types", []) and slot.get("max_mb") == OLD_MB else slot
            for slot in contest.material_slots or []
        ]
        if slots != contest.material_slots:
            contest.material_slots = slots
            contest.save(update_fields=["material_slots"])


class Migration(migrations.Migration):
    dependencies = [("contest", "0022_optcg_site")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
