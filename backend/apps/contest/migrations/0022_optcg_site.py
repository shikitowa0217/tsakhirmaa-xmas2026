from django.db import migrations

# One Piece TCG өөрийн тусдаа сайттай (/optcg), ганцаарчилсан бүртгэлтэй болно. Мөр байхгүй бол хаалттай
# төлөвтэй үүсгэнэ. Бүртгэл нээх, хураамж, хугацааг /optcg/admin-аас тохируулна.


def forwards(apps, schema_editor):
    Contest = apps.get_model("contest", "Contest")
    for event in apps.get_model("events", "Event").objects.filter(slug="xmas2026"):
        contest, _ = Contest.objects.get_or_create(
            event=event, slug="optcg",
            defaults={"name": "One Piece TCG Тэмцээн", "form_type": "announcement", "fee": 25000, "max_teams": 32},
        )
        if contest.form_type == "announcement":
            contest.form_type = "tcg_player"
            contest.material_slots = []
            contest.registration_open = False  # зохион байгуулагч шалгаад өөрөө нээнэ
            contest.name_en = contest.name_en or "One Piece TCG Tournament"
            contest.save()


def backwards(apps, schema_editor):
    apps.get_model("contest", "Contest").objects.filter(slug="optcg", form_type="tcg_player").update(form_type="announcement")


class Migration(migrations.Migration):
    dependencies = [("contest", "0021_tcg_player_form"), ("events", "0016_fill_english_content")]
    operations = [migrations.RunPython(forwards, backwards)]
