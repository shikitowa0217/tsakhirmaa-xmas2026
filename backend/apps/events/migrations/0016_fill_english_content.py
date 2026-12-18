"""Одоо байгаа агуулгын англи орчуулга (FAQ, байршил).

Монгол эх нь яг таарсан, англи нь хоосон үед л бөглөнө: админаас засагдсан текстэд хуучин орчуулга
тавихгүй. Бөглөөгүй хэсэг сайтын англи хувилбарт монголоороо харагдах тул админаас нөхнө.
"""

from django.db import migrations

VENUES = {"Улаанбаатар Театр": "Ulaanbaatar Theater", "МҮЭСТО, Их танхим": "MÜESTO, Grand Hall"}

# (асуулт, хариулт, question_en, answer_en)
FAQ = [
    (
        "Өдөрлөг хэзээ, хаана болох вэ?",
        "Өдөрлөг 2027 оны 1-р сарын 17-ны өдөр (Ням) 12:00–18:00 цагт МҮЭ-ийн соёлын төв ордон (МҮЭСТО)-д болно. Газрын зургийг «Байршил» хэсгээс харна уу.",
        "When and where is the event?",
        "The event takes place on Sunday, January 17, 2027, from 12:00 to 18:00 at the Central Cultural Palace of Trade Unions (MÜESTO). See the “Location” section for a map.",
    ),
    (
        "Тасалбараа хэрхэн захиалах вэ?",
        (
            "- Дэлгэцийн доод талын «Тасалбар захиалах» товчийг дарж тасалбарын төрөл болон тоогоо сонгоно.\n"
            "- Шилжүүлэх данс, дансны эзэмшигчийн нэр, нийт үнийн дүн, гүйлгээний утга буюу 6 оронтой код гарч ирнэ.\n"
            "- Дээрх мэдээллийн дагуу шилжүүлэг хийснээр 2–3 цагийн дотор баталгаажна.\n"
            "- Тасалбарыг зөвхөн нэвтэрсэн, бүртгэлтэй хэрэглэгч захиална. Баталгаажсаны дараа QR код болон тасалбарын дугаар таны бүртгэлийн имэйл рүү илгээгдэж, «Миний тасалбар» хэсэгт харагдана."
        ),
        "How do I order tickets?",
        (
            "- Tap the “Order tickets” button at the bottom of the screen, then choose a ticket type and quantity.\n"
            "- You will see the bank account, the account holder's name, the total amount and the transfer description, which is a 6-character code.\n"
            "- Make the transfer using these details. Your payment will be confirmed within 2–3 hours.\n"
            "- Only registered users who are logged in can order tickets. Once your payment is confirmed, the QR code and ticket number are sent to your account email and shown under “My tickets”."
        ),
    ),
    (
        "Нэвтрэхгүйгээр захиалж болох уу?",
        "Үгүй. Тасалбарыг зөвхөн бүртгэлтэй хэрэглэгч захиална. Бүртгүүлэхдээ имэйл болон утасны дугаараа баталгаажуулна. Нэвтэрч захиалснаар тасалбар тань «Миний тасалбар» хэсэгт хадгалагдаж, имэйл рүү тань мөн очно.",
        "Can I order without logging in?",
        "No. Only registered users can order tickets. You verify your email and phone number when you register. When you order while logged in, your ticket is saved under “My tickets” and also sent to your email.",
    ),
    (
        "Гүйлгээний утга дээр юу бичих вэ?",
        "Захиалгын 6 оронтой кодыг л бичнэ. Код бичихээ мартсан эсвэл буруу бичсэн бол утасны дугаараа бичээрэй — хариуцсан ажилтан тухайн дугаараар холбогдож шалгана.",
        "What should I write in the transfer description?",
        "Write only your 6-character order code. If you forgot the code or entered it incorrectly, write your phone number instead and our staff will call that number to check.",
    ),
    (
        "Төлбөр хэзээ баталгаажих вэ?",
        "Таны төлбөр 2–3 цагийн дотор баталгаажна. Баталгаажмагц тасалбарын QR код имэйлээр илгээгдэнэ.",
        "When will my payment be confirmed?",
        "Your payment will be confirmed within 2–3 hours. As soon as it is confirmed, your ticket's QR code is sent to you by email.",
    ),
    (
        "Тасалбараа хаанаас харах вэ?",
        "Төлбөр баталгаажмагц QR код бүхий тасалбар таны бүртгэлийн имэйл рүү очиж, «Миний тасалбар» хэсэгт харагдана.",
        "Where can I see my ticket?",
        "Once your payment is confirmed, a ticket with a QR code is sent to your account email and appears under “My tickets”.",
    ),
    (
        "Нэг QR кодоор хэдэн хүн орох вэ?",
        "Нэг захиалгад нэг QR код үүснэ бөгөөд захиалсан тоогоороо хүнд хүчинтэй. Тиймээс бүгдээрээ хамт нэвтэрнэ. QR нэг удаа уншуулмагц ашиглагдсан болох тул бусдад бүү дамжуулаарай.",
        "How many people can enter with one QR code?",
        "Each order has one QR code, valid for the number of people you ordered for, so everyone needs to enter together. The QR code counts as used as soon as it is scanned once, so please do not share it with others.",
    ),
    (
        "Тасалбарын имэйл ирэхгүй байна, яах вэ?",
        "Эхлээд имэйлийнхээ Spam / Promotions хавтсыг шалгаарай. Төлбөр хийснээс хойш 2–3 цаг өнгөрсөн ч ирээгүй бол сайтын доод хэсгийн «Холбоо барих» хаягаар холбогдоно уу.",
        "I haven't received my ticket email. What should I do?",
        "First, check your Spam / Promotions folder. If it still hasn't arrived more than 2–3 hours after you paid, please reach us using the “Contact” details at the bottom of the site.",
    ),
    (
        "Багийн косплей тэмцээнд хэрхэн бүртгүүлэх вэ?",
        "Нэвтэрсний дараа «Косплей тэмцээн» хэсэгт орж «Бүртгүүлэх» товчийг дарна. 3–7 гишүүнтэй баг бүртгүүлэх бөгөөд нийт 15 баг оролцоно. Бүртгэл 2026 оны 12-р сарын 25-ны 23:59 хүртэл.",
        "How do I register for the team cosplay contest?",
        "Log in, open “Cosplay contest” and press “Register”. Teams of 3–7 members can register, and a total of 15 teams will take part. Registration is open until 23:59 on December 25, 2026.",
    ),
    (
        "Тэмцээний бүртгэлийн хураамж хэд вэ, яаж төлөх вэ?",
        "Гишүүн бүрээс 25,000₮. Бүртгүүлсний дараа танай багт нэг төлбөрийн код өгөгдөнө. Гишүүд тус тусдаа ч, хэд хэдээрээ нийлж ч тэр кодоор шилжүүлж болно. 2026 оны 12-р сарын 25-ны 23:59 хүртэл төлснөөр бүртгэл баталгаажна.",
        "How much is the contest registration fee and how do I pay it?",
        "25,000₮ per member. After you register, your team receives one payment code. Members can transfer separately or together using that code. Your registration is confirmed once the fee is paid, no later than 23:59 on December 25, 2026.",
    ),
    (
        "Үзүүлбэрийн ая, зохиолоо хэрхэн илгээх вэ?",
        "«Косплей тэмцээн» → «Бүртгэл» хэсэгт 2027 оны 1-р сарын 8-ны 23:59 хүртэл байршуулна. Ая (аудио, 30MB хүртэл) эсвэл үзүүлбэрийн бичлэг (видео, 150MB хүртэл), зохиол (pdf, docx, txt) илгээнэ.",
        "How do we submit our performance music and script?",
        "Upload them under “Cosplay contest” → “Registration” by 23:59 on January 8, 2027. Submit your music (audio, up to 30MB) or performance video (up to 150MB), and your script (pdf, docx, txt).",
    ),
    (
        "Үзүүлбэр хэдэн минут байх вэ?",
        "Гишүүдийн тооноос хамаарна: 3 гишүүн — 2:00, 4 гишүүн — 3:00, 5 гишүүн — 4:00, 6 гишүүн — 5:00, 7 гишүүн — 6:00.",
        "How long is each performance?",
        "It depends on the number of members: 3 members — 2:00, 4 members — 3:00, 5 members — 4:00, 6 members — 5:00, 7 members — 6:00.",
    ),
    (
        "Ямар дүр сонгож болох вэ?",
        "Сэдэв чөлөөтэй. Гагцхүү олон нийтэд хүрсэн албан ёсны дүр байх ёстой бөгөөд хувцас хэрэглэлийн 60-аас дээш хувийг өөрсдөө гараар урласан байна.",
        "Which characters can we choose?",
        "The theme is open. However, each character must be an official, publicly released character, and at least 60% of the costume and props must be handmade by you.",
    ),
]


def forwards(apps, schema_editor):
    Event = apps.get_model("events", "Event")
    FaqItem = apps.get_model("events", "FaqItem")
    for venue, venue_en in VENUES.items():
        Event.objects.filter(venue=venue, venue_en="").update(venue_en=venue_en)
    for question, answer, question_en, answer_en in FAQ:
        FaqItem.objects.filter(question=question, question_en="").update(question_en=question_en)
        FaqItem.objects.filter(question=question, answer=answer, answer_en="").update(answer_en=answer_en)


class Migration(migrations.Migration):
    dependencies = [("events", "0015_english_content")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
