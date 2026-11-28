from django.db import migrations, models

VENUE = "МҮЭСТО, Их танхим"
MAP_EMBED = (
    "https://www.google.com/maps/embed?pb=!1m18!1m12!1m3!1d562.1722526496435!2d106.89441602418165!3d47.91400012422342"
    "!2m3!1f0!2f0!3f0!3m2!1i1024!2i768!4f13.1!3m3!1m2!1s0x5d9692561b2befef%3A0xcebd6657d01d56fb!2z0JzSrtCt0KHQotCe"
    "!5e0!3m2!1sen!2smn!4v1795895159400!5m2!1sen!2smn"
)

FAQ_QUESTION = "Өдөрлөг хэзээ, хаана болох вэ?"
OLD_ANSWER = (
    "Өдөрлөг 2027 оны 1-р сарын 17-ны өдөр (Ням) 12:00–18:00 цагт болно. "
    "Байршлыг тун удахгүй зарлана. Шинэ мэдээллийг энэ сайт болон манай сошиал хуудсуудаас хараарай."
)
NEW_ANSWER = (
    "Өдөрлөг 2027 оны 1-р сарын 17-ны өдөр (Ням) 12:00–18:00 цагт МҮЭСТО-гийн Их танхимд болно. "
    "Газрын зургийг «Байршил» хэсгээс харна уу."
)


def forwards(apps, schema_editor):
    # Admin-аас өөрчлөөгүй (хуучин seed хэвээр) бол л шинэчилнэ.
    apps.get_model("events", "Event").objects.filter(slug="xmas2026", venue="Evento Ballroom").update(
        venue=VENUE, map_embed=MAP_EMBED
    )
    apps.get_model("events", "FaqItem").objects.filter(question=FAQ_QUESTION, answer=OLD_ANSWER).update(answer=NEW_ANSWER)


def backwards(apps, schema_editor):
    apps.get_model("events", "Event").objects.filter(slug="xmas2026", venue=VENUE).update(venue="Evento Ballroom")
    apps.get_model("events", "FaqItem").objects.filter(question=FAQ_QUESTION, answer=NEW_ANSWER).update(answer=OLD_ANSWER)


class Migration(migrations.Migration):
    dependencies = [("events", "0012_faq_video_150mb")]
    operations = [
        migrations.AddField(
            model_name="event",
            name="address",
            field=models.CharField(blank=True, max_length=300, verbose_name="Дэлгэрэнгүй хаяг"),
        ),
        migrations.AddField(
            model_name="event",
            name="map_embed",
            field=models.URLField(blank=True, max_length=1000, verbose_name="Газрын зургийн embed"),
        ),
        migrations.AddField(
            model_name="event",
            name="date_tba",
            field=models.BooleanField(default=False, verbose_name="Огноо зарлагдаагүй"),
        ),
        migrations.AddField(
            model_name="event",
            name="venue_tba",
            field=models.BooleanField(default=False, verbose_name="Байршил зарлагдаагүй"),
        ),
        migrations.RunPython(forwards, backwards),
    ]
