"""Нэвтрэхгүйгээр QPay-ээр тасалбар авах боломжтой болсон тул FAQ-ийн хариултыг шинэчилнэ.

Хуучин хариулт яг таарсан үед л солино: админаас өөрөөр засагдсан текстэд хүрэхгүй.
"""

from django.db import migrations

# (асуулт, хуучин хариулт, шинэ хариулт, хуучин answer_en, шинэ answer_en)
FAQ = [
    (
        "Тасалбараа хэрхэн захиалах вэ?",
        (
            "- Дэлгэцийн доод талын «Тасалбар захиалах» товчийг дарж тасалбарын төрөл болон тоогоо сонгоно.\n"
            "- Шилжүүлэх данс, дансны эзэмшигчийн нэр, нийт үнийн дүн, гүйлгээний утга буюу 6 оронтой код гарч ирнэ.\n"
            "- Дээрх мэдээллийн дагуу шилжүүлэг хийснээр 2–3 цагийн дотор баталгаажна.\n"
            "- Тасалбарыг зөвхөн нэвтэрсэн, бүртгэлтэй хэрэглэгч захиална. Баталгаажсаны дараа QR код болон тасалбарын дугаар таны бүртгэлийн имэйл рүү илгээгдэж, «Миний тасалбар» хэсэгт харагдана."
        ),
        (
            "- Дэлгэцийн доод талын «Тасалбар захиалах» товчийг дарж тасалбарын төрөл болон тоогоо сонгоно.\n"
            "- Нэвтрэхгүйгээр: нэр, утас, имэйлээ оруулаад QPay-ээр төлнө. QR тасалбар тань шууд дэлгэц дээр гарч, имэйл рүү тань очно.\n"
            "- Нэвтэрч захиалбал: QPay-ээр эсвэл дансаар шилжүүлж төлнө. Дансаар шилжүүлэхдээ гүйлгээний утгад 6 оронтой кодоо бичнэ — 2–3 цагийн дотор баталгаажна. Тасалбар тань имэйлээр очиж, «Миний тасалбар» хэсэгт хадгалагдана."
        ),
        (
            "- Tap the “Order tickets” button at the bottom of the screen, then choose a ticket type and quantity.\n"
            "- You will see the bank account, the account holder's name, the total amount and the transfer description, which is a 6-character code.\n"
            "- Make the transfer using these details. Your payment will be confirmed within 2–3 hours.\n"
            "- Only registered users who are logged in can order tickets. Once your payment is confirmed, the QR code and ticket number are sent to your account email and shown under “My tickets”."
        ),
        (
            "- Tap the “Order tickets” button at the bottom of the screen, then choose a ticket type and quantity.\n"
            "- Without logging in: enter your name, phone number and email, then pay with QPay. Your QR ticket appears on the screen right away and is also sent to your email.\n"
            "- Logged in: pay with QPay or by bank transfer. For a bank transfer, write your 6-character code as the transfer description; it is confirmed within 2–3 hours. Your ticket is sent by email and saved under “My tickets”."
        ),
    ),
    (
        "Нэвтрэхгүйгээр захиалж болох уу?",
        "Үгүй. Тасалбарыг зөвхөн бүртгэлтэй хэрэглэгч захиална. Бүртгүүлэхдээ имэйл болон утасны дугаараа баталгаажуулна. Нэвтэрч захиалснаар тасалбар тань «Миний тасалбар» хэсэгт хадгалагдаж, имэйл рүү тань мөн очно.",
        "Болно. Нэр, утас, имэйлээ оруулаад QPay-ээр төлмөгц QR тасалбар тань дэлгэц дээр гарч, имэйл рүү тань очно. Имэйлээ зөв бичсэн эсэхээ шалгаарай. Нэвтэрч захиалбал тасалбар тань «Миний тасалбар» хэсэгт мөн хадгалагдана.",
        "No. Only registered users can order tickets. You verify your email and phone number when you register. When you order while logged in, your ticket is saved under “My tickets” and also sent to your email.",
        "Yes. Enter your name, phone number and email, then pay with QPay. Your QR ticket appears on the screen and is also sent to your email, so please check that your email address is correct. If you order while logged in, your ticket is also saved under “My tickets”.",
    ),
    (
        "Төлбөр хэзээ баталгаажих вэ?",
        "Таны төлбөр 2–3 цагийн дотор баталгаажна. Баталгаажмагц тасалбарын QR код имэйлээр илгээгдэнэ.",
        "QPay-ээр төлсөн бол шууд, дансаар шилжүүлсэн бол 2–3 цагийн дотор баталгаажна. Баталгаажмагц тасалбарын QR код имэйлээр илгээгдэнэ.",
        "Your payment will be confirmed within 2–3 hours. As soon as it is confirmed, your ticket's QR code is sent to you by email.",
        "QPay payments are confirmed right away, and bank transfers within 2–3 hours. As soon as your payment is confirmed, your ticket's QR code is sent to you by email.",
    ),
    (
        "Тасалбараа хаанаас харах вэ?",
        "Төлбөр баталгаажмагц QR код бүхий тасалбар таны бүртгэлийн имэйл рүү очиж, «Миний тасалбар» хэсэгт харагдана.",
        "Төлбөр баталгаажмагц QR код бүхий тасалбар таны имэйл рүү очно. Нэвтэрч захиалсан бол «Миний тасалбар» хэсэгт, нэвтрэхгүйгээр захиалсан бол захиалсан төхөөрөмжийнхөө «Тасалбар захиалах» хуудсанд мөн харагдана.",
        "Once your payment is confirmed, a ticket with a QR code is sent to your account email and appears under “My tickets”.",
        "Once your payment is confirmed, a ticket with a QR code is sent to your email. It also appears under “My tickets” if you ordered while logged in, or on the “Order tickets” page of the device you ordered from if you did not.",
    ),
]


def forwards(apps, schema_editor):
    FaqItem = apps.get_model("events", "FaqItem")
    for question, old, new, old_en, new_en in FAQ:
        FaqItem.objects.filter(question=question, answer=old).update(answer=new)
        FaqItem.objects.filter(question=question, answer_en=old_en).update(answer_en=new_en)


class Migration(migrations.Migration):
    dependencies = [("events", "0016_fill_english_content")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
