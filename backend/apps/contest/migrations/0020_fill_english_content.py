from django.db import migrations

# Монгол нэр яг таарсан, англи нь хоосон үед л бөглөнө (events 0016-тай адил).
NAMES = {
    "Багийн косплей тэмцээн": "Team Cosplay Contest",
}
SLOTS = {"Үзүүлбэрийн ая / бичлэг": "Performance music / video", "Зохиол": "Script"}


def forwards(apps, schema_editor):
    Contest = apps.get_model("contest", "Contest")
    for contest in Contest.objects.all():
        if not contest.name_en:
            contest.name_en = NAMES.get(contest.name, "")
        contest.material_slots = [
            {**slot, "label_en": SLOTS[slot["label"]]}
            if slot.get("label") in SLOTS and not slot.get("label_en") else slot
            for slot in contest.material_slots or []
        ]
        contest.save(update_fields=["name_en", "material_slots"])


class Migration(migrations.Migration):
    dependencies = [("contest", "0019_english_content")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
