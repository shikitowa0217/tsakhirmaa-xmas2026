from django.db import migrations


def forwards(apps, schema_editor):
    FaqItem = apps.get_model("events", "FaqItem")
    FaqItem.objects.filter(question="Бүртгэлгүй (нэвтрэхгүйгээр) захиалж болох уу?").update(
        question="Нэвтрэхгүйгээр захиалж болох уу?"
    )
    for item in FaqItem.objects.filter(answer__contains="зохион байгуулагч тухайн дугаараар"):
        item.answer = item.answer.replace("зохион байгуулагч тухайн дугаараар", "хариуцсан ажилтан тухайн дугаараар")
        item.save(update_fields=["answer"])


class Migration(migrations.Migration):
    dependencies = [("events", "0007_faq_ticket_spelling")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
