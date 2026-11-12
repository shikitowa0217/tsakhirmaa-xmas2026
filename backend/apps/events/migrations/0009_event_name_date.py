import datetime

from django.db import migrations

NAME = "Cosplay X-Mas with Tsakhirmaa"
FAQ_QUESTION = "Өдөрлөг хэзээ, хаана болох вэ?"
FAQ_ANSWER = (
    "Өдөрлөгийн огноо, байршлыг тун удахгүй зарлана. "
    "Шинэ мэдээллийг энэ сайт болон манай сошиал хуудсуудаас хараарай."
)


def forwards(apps, schema_editor):
    apps.get_model("events", "Event").objects.filter(slug="xmas2026").update(
        name=NAME, date=datetime.date(2026, 12, 20)
    )
    # Огноо, байршил тодорхой болтол «тун удахгүй».
    apps.get_model("events", "FaqItem").objects.filter(question=FAQ_QUESTION).update(answer=FAQ_ANSWER)


class Migration(migrations.Migration):
    dependencies = [("events", "0008_faq_wording")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
