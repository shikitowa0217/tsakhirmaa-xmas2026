from django.db import migrations


class Migration(migrations.Migration):
    """Хуучин markdown удирдамж (`description`)-ийг устгана.

    Сайт `rules` (JSON)-ийг ашигладаг; `description` нь хуучирсан мэдээлэлтэй (он, хугацаа, шагнал)
    public API-д харагдсаар байсан бөгөөд админаас засах боломжгүй байсан.
    """

    dependencies = [
        ("contest", "0015_contest_rules"),
    ]

    operations = [
        migrations.RemoveField(model_name="contest", name="description"),
    ]
