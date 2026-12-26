"""QPay төлбөр шууд баталгаажих тул «имэйл ирэхгүй байна» хариултын хүлээх хугацааг төлбөрийн хэлбэрээр салгана.

Хуучин хариулт яг таарсан үед л солино: админаас өөрөөр засагдсан текстэд хүрэхгүй.
"""

from django.db import migrations

QUESTION = "Тасалбарын имэйл ирэхгүй байна, яах вэ?"

OLD = "Эхлээд имэйлийнхээ Spam / Promotions хавтсыг шалгаарай. Төлбөр хийснээс хойш 2–3 цаг өнгөрсөн ч ирээгүй бол сайтын доод хэсгийн «Холбоо барих» хаягаар холбогдоно уу."
NEW = "Эхлээд имэйлийнхээ Spam / Promotions хавтсыг шалгаарай. QPay-ээр төлснөөс хойш 10 минут, дансаар шилжүүлснээс хойш 2–3 цаг өнгөрсөн ч ирээгүй бол сайтын доод хэсгийн «Холбоо барих» хаягаар холбогдоно уу."

OLD_EN = "First, check your Spam / Promotions folder. If it still hasn't arrived more than 2–3 hours after you paid, please reach us using the “Contact” details at the bottom of the site."
NEW_EN = "First, check your Spam / Promotions folder. If it still hasn't arrived 10 minutes after paying with QPay, or 2–3 hours after a bank transfer, please reach us using the “Contact” details at the bottom of the site."


def forwards(apps, schema_editor):
    FaqItem = apps.get_model("events", "FaqItem")
    FaqItem.objects.filter(question=QUESTION, answer=OLD).update(answer=NEW)
    FaqItem.objects.filter(question=QUESTION, answer_en=OLD_EN).update(answer_en=NEW_EN)


class Migration(migrations.Migration):
    dependencies = [("events", "0017_faq_guest_order")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
