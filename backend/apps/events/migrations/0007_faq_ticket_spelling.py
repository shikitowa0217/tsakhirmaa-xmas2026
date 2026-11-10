from django.db import migrations

FIXES = [("Дээрхи ", "Дээрх "), ("Баталгаажсний ", "Баталгаажсаны ")]


def forwards(apps, schema_editor):
    FaqItem = apps.get_model("events", "FaqItem")
    for item in FaqItem.objects.filter(question="Тасалбараа хэрхэн захиалах вэ?"):
        for old, new in FIXES:
            item.answer = item.answer.replace(old, new)
        item.save(update_fields=["answer"])


class Migration(migrations.Migration):
    dependencies = [("events", "0006_faq_ticket_hours")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
