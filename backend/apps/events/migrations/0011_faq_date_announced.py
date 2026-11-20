from django.db import migrations

FAQ_QUESTION = "Өдөрлөг хэзээ, хаана болох вэ?"
OLD = (
    "Өдөрлөгийн огноо, байршлыг тун удахгүй зарлана. "
    "Шинэ мэдээллийг энэ сайт болон манай сошиал хуудсуудаас хараарай."
)
NEW = (
    "Өдөрлөг 2027 оны 1-р сарын 17-ны өдөр (Ням) 12:00–18:00 цагт болно. "
    "Байршлыг тун удахгүй зарлана. Шинэ мэдээллийг энэ сайт болон манай сошиал хуудсуудаас хараарай."
)


def forwards(apps, schema_editor):
    apps.get_model("events", "FaqItem").objects.filter(question=FAQ_QUESTION, answer=OLD).update(answer=NEW)


def backwards(apps, schema_editor):
    apps.get_model("events", "FaqItem").objects.filter(question=FAQ_QUESTION, answer=NEW).update(answer=OLD)


class Migration(migrations.Migration):
    dependencies = [("events", "0010_event_date_2027")]
    operations = [migrations.RunPython(forwards, backwards)]
