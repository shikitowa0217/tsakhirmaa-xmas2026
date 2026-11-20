from django.db import migrations

OLD = "арга хэмжээний өдөр зохион байгуулагдана. Огноо, байршлыг тун удахгүй зарлана."
NEW = "арга хэмжээний өдөр буюу 2027 оны 1-р сарын 17-ны өдөр зохион байгуулагдана. Байршлыг тун удахгүй зарлана."


def _replace(apps, old, new):
    Contest = apps.get_model("contest", "Contest")
    for contest in Contest.objects.filter(description__contains=old):
        contest.description = contest.description.replace(old, new)
        contest.save(update_fields=["description"])


class Migration(migrations.Migration):
    dependencies = [("contest", "0011_event_date")]
    operations = [
        migrations.RunPython(lambda apps, se: _replace(apps, OLD, NEW), lambda apps, se: _replace(apps, NEW, OLD))
    ]
