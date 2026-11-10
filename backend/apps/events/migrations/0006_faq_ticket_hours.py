from django.db import migrations


def forwards(apps, schema_editor):
    FaqItem = apps.get_model("events", "FaqItem")
    for item in FaqItem.objects.filter(answer__contains="1-2 цагийн дотор"):
        item.answer = item.answer.replace("1-2 цагийн дотор", "2–3 цагийн дотор")
        item.save(update_fields=["answer"])


class Migration(migrations.Migration):
    dependencies = [("events", "0005_faq_ticket_howto")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
