from django.db import migrations, models

from apps.contest.models import new_share_token


def fill_tokens(apps, schema_editor):
    ContestRegistration = apps.get_model("contest", "ContestRegistration")
    for reg in ContestRegistration.objects.filter(share_token__isnull=True):
        reg.share_token = new_share_token()
        reg.save(update_fields=["share_token"])


class Migration(migrations.Migration):
    dependencies = [("contest", "0009_rules_tdb_account")]

    operations = [
        # Байгаа бүртгэл бүрт өөр токен өгөхийн тулд эхлээд null-тай нэмээд дараа нь бөглөнө.
        migrations.AddField(
            model_name="contestregistration",
            name="share_token",
            field=models.CharField(editable=False, max_length=32, null=True, verbose_name="Хуваалцах токен"),
        ),
        migrations.RunPython(fill_tokens, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="contestregistration",
            name="share_token",
            field=models.CharField(
                default=new_share_token, editable=False, max_length=32, unique=True, verbose_name="Хуваалцах токен"
            ),
        ),
    ]
