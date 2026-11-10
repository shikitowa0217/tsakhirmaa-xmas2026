from django.db import migrations

OLD_QUESTION = "Тасалбарыг хэрхэн захиалах вэ?"
NEW_QUESTION = "Тасалбараа хэрхэн захиалах вэ?"
# "- " эхэлсэн мөрүүд сайтад жагсаалт болж харагдана.
NEW_ANSWER = (
    "- Цэснээс «Тасалбар» хэсэгт орж тасалбарын төрөл болон тоогоо сонгоно.\n"
    "- Шилжүүлэх данс, дансны эзэмшигчийн нэр, нийт үнийн дүн, гүйлгээний утга буюу 6 оронтой код гарч ирнэ.\n"
    "- Дээрхи мэдээллийн дагуу шилжүүлэг хийснээр 1-2 цагийн дотор баталгаажна.\n"
    "- Баталгаажсний дараа таны бүртгэл дээр, эсвэл захиалах үед оруулсан цахим хаяг руу QR код болон "
    "тасалбарын дугаар илгээгдэнэ."
)


def forwards(apps, schema_editor):
    FaqItem = apps.get_model("events", "FaqItem")
    FaqItem.objects.filter(question=OLD_QUESTION).update(question=NEW_QUESTION, answer=NEW_ANSWER)


class Migration(migrations.Migration):
    dependencies = [("events", "0004_seed_faq")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
