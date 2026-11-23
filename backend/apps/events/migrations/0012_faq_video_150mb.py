from django.db import migrations

FAQ_QUESTION = "Үзүүлбэрийн ая, зохиолоо хэрхэн илгээх вэ?"
OLD_PART = "бичлэг (видео, 100MB хүртэл)"
NEW_PART = "бичлэг (видео, 150MB хүртэл)"


def _swap(apps, old, new):
    FaqItem = apps.get_model("events", "FaqItem")
    for item in FaqItem.objects.filter(question=FAQ_QUESTION, answer__contains=old):
        item.answer = item.answer.replace(old, new)
        item.save(update_fields=["answer"])


def forwards(apps, schema_editor):
    _swap(apps, OLD_PART, NEW_PART)


def backwards(apps, schema_editor):
    _swap(apps, NEW_PART, OLD_PART)


class Migration(migrations.Migration):
    dependencies = [("events", "0011_faq_date_announced")]
    operations = [migrations.RunPython(forwards, backwards)]
