from django.db import migrations


def update_account(apps, schema_editor):
    Contest = apps.get_model("contest", "Contest")
    for c in Contest.objects.filter(slug="cosplay"):
        c.description = c.description.replace(
            "Хаан банкны 5252355619 (Баяртогтох Мөнхжин) дансанд",
            "Худалдаа хөгжлийн банкны 4005937721 (MN03 0004 00 4005937721) дансанд",
        )
        c.save(update_fields=["description"])


class Migration(migrations.Migration):
    dependencies = [("contest", "0008_cosplay_rules")]
    operations = [migrations.RunPython(update_account, migrations.RunPython.noop)]
