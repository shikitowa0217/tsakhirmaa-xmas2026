from django.db import migrations

OLD = (
    "арга хэмжээний өдөр буюу 2026 оны 12-р сарын 19-ний өдөр Evento Ballroom-д зохион байгуулагдана."
)
NEW = "арга хэмжээний өдөр зохион байгуулагдана. Огноо, байршлыг тун удахгүй зарлана."


def forwards(apps, schema_editor):
    Contest = apps.get_model("contest", "Contest")
    for contest in Contest.objects.filter(description__contains=OLD):
        contest.description = contest.description.replace(OLD, NEW)
        contest.save(update_fields=["description"])


class Migration(migrations.Migration):
    dependencies = [("contest", "0010_contestregistration_share_token")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
