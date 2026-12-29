import type { Lang } from "./lang";

/*
 * Backend болон сайтын алдаа, төлөвийн текстийн англи орчуулга. Backend зөвхөн монголоор хариулдаг тул
 * харуулахын өмнө энд орчуулна (Field, FormError автоматаар). Танигдаагүй текст монголоороо үлдэнэ —
 * backend-д шинэ мессеж нэмбэл энд нэмнэ.
 */
const EXACT: Record<string, string> = {
  // Төлөв
  "Төлбөр хүлээгдэж буй": "Payment pending",
  "Төлбөр хүлээгдэж байна": "Payment pending",
  "Төлбөр баталгаажсан": "Payment confirmed",
  "Цуцлагдсан": "Cancelled",
  "Хүчинтэй": "Valid",
  "Ашиглагдсан": "Used",
  "Илгээгээгүй": "Not submitted",
  "Илгээсэн, хянагдаж байна": "Submitted, under review",
  "Баталгаажсан": "Approved",
  "Засах шаардлагатай": "Changes needed",
  "Худалдаа хөгжлийн банк": "Trade and Development Bank (TDB)",
  // QPay
  "Энэ төлбөрийг QPay-ээр төлөх боломжгүй.": "This payment can't be paid with QPay.",
  "QPay түр ажиллахгүй байна. Дансаар шилжүүлэх эсвэл дараа дахин оролдоно уу.": "QPay is temporarily unavailable. Please pay by bank transfer or try again later.",
  "QPay түр ажиллахгүй байна. Түр хүлээгээд дахин оролдоно уу.": "QPay is temporarily unavailable. Please wait a moment and try again.",
  "QPay-ээр төлөх боломжгүй байна. Нэвтэрч, дансаар шилжүүлж захиална уу.": "QPay is not available. Please log in and pay by bank transfer.",
  "Гүйлгээг шалгаж чадсангүй. Түр хүлээгээд дахин оролдоно уу.": "Could not check the payment. Please wait a moment and try again.",
  "Нэр, утас, имэйлээ оруулна уу.": "Please enter your name, phone number and email.",
  // Ерөнхий
  "Алдаа гарлаа.": "Something went wrong.",
  "Алдаа гарлаа. Дахин оролдоно уу.": "Something went wrong. Please try again.",
  "Сервертэй холбогдож чадсангүй. Интернэт холболтоо шалгана уу.": "Could not reach the server. Please check your internet connection.",
  "Мэдээлэл ачаалж чадсангүй.": "Could not load the information.",
  "Файл татаж чадсангүй.": "Could not download the file.",
  "Энэ талбарыг бөглөнө үү.": "This field is required.",
  "Зөв имэйл хаяг оруулна уу.": "Enter a valid email address.",
  "Тоо оруулна уу.": "Enter a number.",
  "Жагсаалт хоосон байж болохгүй.": "This list cannot be empty.",
  "Өгөгдөл буруу байна.": "Invalid data.",
  "Хүсэлт буруу байна.": "Invalid request.",
  "Олдсонгүй.": "Not found.",
  "Нэвтэрнэ үү.": "Please log in.",
  "Танд энэ үйлдлийг хийх эрх байхгүй.": "You do not have permission to do this.",
  "Хэт олон хүсэлт илгээлээ. Түр хүлээгээд дахин оролдоно уу.": "Too many requests. Please wait a moment and try again.",
  "Хэт олон оролдлого хийлээ. Түр хүлээгээд дахин оролдоно уу.": "Too many attempts. Please wait a moment and try again.",
  // Нэвтрэх, бүртгүүлэх
  "Нэвтрэх хугацаа дууссан. Дахин нэвтэрнэ үү.": "Your session has expired. Please log in again.",
  "Нэвтрэх нэр эсвэл нууц үг буруу байна.": "Incorrect login or password.",
  "Нууц үг таарахгүй байна.": "Passwords do not match.",
  "Утасны дугаар 8 оронтой байх ёстой.": "The phone number must have 8 digits.",
  "Энэ имэйлээр бүртгэл үүссэн байна.": "An account with this email already exists.",
  "Энэ дугаараар бүртгэл үүссэн байна.": "An account with this phone number already exists.",
  "Энэ имэйлээр бүртгэл үүссэн байна. Нэвтэрнэ үү.": "An account with this email already exists. Please log in.",
  "Энэ дугаараар бүртгэл үүссэн байна. Нэвтэрнэ үү.": "An account with this phone number already exists. Please log in.",
  "Энэ имэйл эсвэл дугаараар бүртгэл үүссэн байна. Нэвтэрнэ үү.": "An account with this email or phone number already exists. Please log in.",
  "Имэйлийн код буруу эсвэл хугацаа нь дууссан.": "The email code is incorrect or has expired.",
  "Код буруу эсвэл хугацаа нь дууссан байна. Шинэ код авна уу.": "The code is incorrect or has expired. Please request a new one.",
  "Баталгаажуулах хугацаа дууссан эсвэл олон удаа буруу оруулсан. Дахин бүртгүүлнэ үү.":
    "The verification period has expired or the code was entered incorrectly too many times. Please register again.",
  "Энэ имэйл рүү хэт олон код илгээсэн байна. Түр хүлээгээд дахин оролдоно уу.":
    "Too many codes have been sent to this email. Please wait a moment and try again.",
  "Энэ нууц үг хэтэрхий нийтлэг байна.": "This password is too common.",
  "Нууц үг дан тооноос бүрдсэн байна.": "This password is entirely numeric.",
  // Тасалбар
  "Тасалбар захиалахын тулд нэвтэрнэ үү.": "Please log in to order tickets.",
  "Энэ тасалбар борлуулалтад байхгүй байна.": "This ticket is not on sale.",
  "Промо код буруу эсвэл идэвхгүй байна.": "Invalid or inactive promo code.",
  "Энэ промо кодын ашиглах тоо дууссан байна.": "This promo code has reached its usage limit.",
  "Энэ тасалбарт промо код хэрэглэх боломжгүй.": "Promo codes can’t be used for this ticket.",
  "Дансаар шилжүүлэх дүн тогтсон тул промо кодыг өөрчлөх боломжгүй.": "The transfer amount is already set, so the promo code can no longer be changed.",
  "Энэ захиалгын төлөх хугацаа дууссан эсвэл төлбөр нь орсон байна.": "This order has expired or has already received a payment.",
  "Хүссэн тоогоор тасалбар үлдээгүй байна. Тоогоо багасгаж үзнэ үү.": "Not enough tickets left. Please try a smaller quantity.",
  "Захиалга олдсонгүй.": "Order not found.",
  "Зөвхөн төлбөр хүлээгдэж буй захиалгыг цуцална.": "Only orders awaiting payment can be cancelled.",
  "Төлбөр орсон захиалгыг цуцлах боломжгүй. Зохион байгуулагчтай холбогдоно уу.":
    "An order that has received a payment cannot be cancelled. Please contact the organizer.",
  // Тэмцээн
  "Тэмцээн олдсонгүй.": "Contest not found.",
  "Энэ тэмцээнд сайтаар бүртгэл авахгүй.": "This contest does not take registrations on this site.",
  "Энэ тэмцээний бүртгэл хаагдсан байна.": "Registration for this contest is closed.",
  "Та энэ тэмцээнд бүртгүүлсэн байна.": "You have already registered for this contest.",
  "Танай багийн бүртгэл аль хэдийн үүссэн байна. Багаа бүртгүүлсэн гишүүнээсээ лавлах эсвэл зохион байгуулагчтай холбогдоно уу.":
    "Your team appears to be registered already. Please check with the member who registered your team or contact the organizer.",
  "Бүртгэлийн хугацаа дууссан тул мэдээллээ засах боломжгүй. Зохион байгуулагчтай холбогдоно уу.":
    "The registration period has ended, so your details can no longer be edited. Please contact the organizer.",
  "Төлбөр баталгаажсан тул гишүүдийн тоог өөрчлөх боломжгүй. Зохион байгуулагчтай холбогдоно уу.":
    "Your payment is confirmed, so the number of members cannot be changed. Please contact the organizer.",
  "Цуцлагдсан бүртгэл байна.": "This registration has been cancelled.",
  "Материал байршуулах хугацаа дууссан.": "The deadline for uploading materials has passed.",
  "Илгээх файлаа сонгоно уу.": "Please choose a file to submit.",
  "Файл илгээхэд хэт удсан тул хүлээж авсангүй. Илүү хурдан интернэтээр дахин оролдоно уу.":
    "The upload took too long and was not accepted. Please try again on a faster connection.",
  "Энэ тэмцээнд ийм файл авахгүй.": "This contest does not accept this file.",
  "Файл байхгүй.": "File not found.",
  "Холбоос буруу эсвэл хүчингүй байна.": "This link is incorrect or no longer valid.",
  "Холбоос буруу байна. Багийн ахлагчаасаа холбоосыг дахин авна уу.": "This link is incorrect. Please ask your team leader for a new one.",
};

/** Утга агуулсан мессежүүд. */
const PATTERNS: [RegExp, string][] = [
  [/^(\d+) мин$/, "$1 min"],
  [/(\d+)-аас ихгүй тэмдэгт оруулна уу\./g, "Enter no more than $1 characters."],
  [/Хамгийн багадаа (\d+) тэмдэгт оруулна уу\./g, "Enter at least $1 characters."],
  [/(\d+)-аас багагүй утга оруулна уу\./g, "Enter a value of at least $1."],
  [/(\d+)-аас ихгүй утга оруулна уу\./g, "Enter a value of at most $1."],
  [/"([^"]*)" сонголт буруу байна\./g, "\"$1\" is not a valid choice."],
  [/Нууц үг хэтэрхий богино байна\. Хамгийн багадаа (\d+) тэмдэгтээс бүрдэх ёстой\./g, "This password is too short. It must contain at least $1 characters."],
  [/Нууц үг .+? мэдээлэлтэй хэтэрхий адилхан байна\./g, "The password is too similar to your personal information."],
  [/Олон удаа буруу оролдсон тул энэ бүртгэлээр нэвтрэх (\d+) минут түр хаагдлаа\. Нууц үгээ мартсан бол «Нууц үгээ мартсан уу\?»-г ашиглана уу\./g,
    "Too many incorrect attempts. Login to this account is locked for $1 min. If you forgot your password, use “Forgot your password?”."],
  [/Танд төлөгдөөгүй захиалга \((.+?)\) байна\. Түүнийг төлөх эсвэл цуцалсны дараа шинээр захиална уу\./g,
    "You have an unpaid order ($1). Please pay for it or cancel it before placing a new one."],
  [/1-(\d+) ширхэг захиална уу\./g, "Please order between 1 and $1 tickets."],
  [/Бүртгэл дүүрсэн байна \((\d+) баг\)\./g, "Registration is full ($1 teams)."],
  [/(\d+) гишүүний мэдээлэл оруулна уу\./g, "Please enter details for $1 members."],
  [/Зөвшөөрөгдөх төрөл: /g, "Allowed file types: "],
  [/Файлын хэмжээ (\d+)MB-аас ихгүй байх ёстой\./g, "The file must be no larger than $1MB."],
  [/Файл ([\d.]+)MB байна — (\d+)MB-аас ихгүй байх ёстой\./g, "The file is $1MB — it must be no larger than $2MB."],
];

// Нэг талбарт хэд хэдэн алдаа зайгаар нийлж ирдэг (errorText) тул өгүүлбэрүүдийг дотроос нь орлуулна; урт нь эхэнд.
const SENTENCES = Object.keys(EXACT)
  .filter((k) => k.endsWith("."))
  .sort((a, b) => b.length - a.length);

export function trMsg(lang: Lang, msg: string): string {
  if (lang === "mn" || !msg) return msg;
  if (EXACT[msg]) return EXACT[msg];
  let out = msg;
  for (const [re, en] of PATTERNS) out = out.replace(re, en);
  if (/[а-яөүё]/i.test(out)) for (const s of SENTENCES) out = out.replaceAll(s, EXACT[s]);
  return out;
}
