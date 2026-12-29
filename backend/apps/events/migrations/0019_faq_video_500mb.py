from django.db import migrations

QUESTION = "Үзүүлбэрийн ая, зохиолоо хэрхэн илгээх вэ?"
# (талбар, хуучин хэсэг, шинэ хэсэг)
PARTS = [
    ("answer", "бичлэг (видео, 150MB хүртэл)", "бичлэг (видео, 500MB хүртэл)"),
    ("answer_en", "performance video (up to 150MB)", "performance video (up to 500MB)"),
]


def _swap(apps, parts):
    FaqItem = apps.get_model("events", "FaqItem")
    for field, old, new in parts:
        for item in FaqItem.objects.filter(question=QUESTION, **{f"{field}__contains": old}):
            setattr(item, field, getattr(item, field).replace(old, new))
            item.save(update_fields=[field])


def forwards(apps, schema_editor):
    _swap(apps, PARTS)


def backwards(apps, schema_editor):
    _swap(apps, [(field, new, old) for field, old, new in PARTS])


class Migration(migrations.Migration):
    dependencies = [("events", "0018_faq_missing_email")]
    operations = [migrations.RunPython(forwards, backwards)]
