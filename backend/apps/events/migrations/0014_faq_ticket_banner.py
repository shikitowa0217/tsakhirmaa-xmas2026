from django.db import migrations

# Цэснээс «Тасалбар»-ыг хассан — захиалга одоо дэлгэцийн доод талын «Тасалбар захиалах» товчоор.
OLD = "Цэснээс «Тасалбар» хэсэгт орж тасалбарын төрөл болон тоогоо сонгоно."
NEW = "Дэлгэцийн доод талын «Тасалбар захиалах» товчийг дарж тасалбарын төрөл болон тоогоо сонгоно."


def forwards(apps, schema_editor):
    FaqItem = apps.get_model("events", "FaqItem")
    for item in FaqItem.objects.filter(answer__contains=OLD):
        item.answer = item.answer.replace(OLD, NEW)
        item.save(update_fields=["answer"])


def backwards(apps, schema_editor):
    FaqItem = apps.get_model("events", "FaqItem")
    for item in FaqItem.objects.filter(answer__contains=NEW):
        item.answer = item.answer.replace(NEW, OLD)
        item.save(update_fields=["answer"])


class Migration(migrations.Migration):
    dependencies = [("events", "0013_event_venue_map")]
    operations = [migrations.RunPython(forwards, backwards)]
