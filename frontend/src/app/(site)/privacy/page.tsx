import type { Metadata } from "next";
import Link from "next/link";
import T from "@/components/T";
import LegalPage from "@/components/legal/LegalPage";
import { CONTACT, EVENT_NAME, ORGANIZER, ORGANIZER_EN } from "@/lib/event";

export const metadata: Metadata = {
  title: `Нууцлалын бодлого | ${EVENT_NAME}`,
  description: `${EVENT_NAME} сайт ямар хувийн мэдээлэл цуглуулж, хэрхэн ашигладаг тухай.`,
};

export default function PrivacyPage() {
  return (
    <LegalPage
      eyebrow={<T mn="Нууцлал" en="Privacy" />}
      title={<T mn="Нууцлалын бодлого" en="Privacy policy" />}
      updated="2026.12.26"
    >
      <T
        mn={
          <>
            <p>
              Энэхүү бодлого нь {ORGANIZER} (цаашид «зохион байгуулагч»)-ийн {EVENT_NAME} өдөрлөгийн сайтаар дамжуулан
              цуглуулах хувийн мэдээлэл, түүнийг ашиглах, хадгалах журмыг тайлбарлана.
            </p>

            <h2>1. Цуглуулах мэдээлэл</h2>
            <ul>
              <li>Бүртгэл: нэр, имэйл хаяг, утасны дугаар, нууц үг (нууц үгийг зөвхөн нууцлагдсан хэлбэрээр хадгална).</li>
              <li>
                Тасалбар: захиалгын мэдээлэл, төлбөрийн код болон дүн, захиалагчийн имэйл, утас, нэр (бүртгэлгүй захиалсан
                хүнийхийг мөн адил).
              </li>
              <li>
                Тэмцээний бүртгэл: багийн нэр, ахлагчийн имэйл, утас, гишүүдийн нэр, дүр, фандом, үзүүлбэрийн ая болон
                зохиолын файл.
              </li>
              <li>Төлбөр: дансны хуулгад тусгагдсан гүйлгээний утга, дүн, огноо, шилжүүлэгчийн нэр.</li>
              <li>Техникийн: IP хаяг, хүсэлтийн огноо (хамгаалалт, хэт олон оролдлогыг хязгаарлах зорилгоор).</li>
            </ul>

            <h2>2. Ашиглах зорилго</h2>
            <ul>
              <li>Бүртгэл үүсгэх, имэйлийг нэг удаагийн кодоор баталгаажуулах, нууц үг сэргээх.</li>
              <li>Тасалбар олгох, QR кодтой тасалбарыг имэйлээр илгээх, үүдэнд шалгах.</li>
              <li>Тэмцээний бүртгэлийг баталгаажуулах, хураамжийг тулгах, оролцогчидтой холбогдох.</li>
              <li>Өдөрлөгтэй холбоотой чухал мэдэгдэл (хуваарь, өөрчлөлт) хүргэх.</li>
            </ul>
            <p>Таны мэдээллийг зар сурталчилгааны зорилгоор гуравдагч этгээдэд худалдахгүй, дамжуулахгүй.</p>

            <h2>3. Гуравдагч талын үйлчилгээ</h2>
            <p>
              Баталгаажуулах код болон тасалбарыг илгээхэд имэйл, SMS илгээх үйлчилгээ үзүүлэгчийг ашиглана. Тэдэнд зөвхөн
              мессеж хүргэхэд шаардлагатай мэдээллийг (имэйл хаяг эсвэл утасны дугаар, мессежийн агуулга) дамжуулна.
              «Байршил» хэсгийн газрын зургийг Google Maps-аас ачаална.
            </p>

            <h2>4. Хадгалах хугацаа</h2>
            <p>
              Мэдээллийг өдөрлөг болон түүнтэй холбоотой тооцоо, санхүүгийн тайлан дуустал хадгална. Хуулиар хадгалах
              шаардлагатай санхүүгийн бүртгэлээс бусад мэдээллийг хүсэлтээр тань устгана.
            </p>

            <h2>5. Хамгаалалт</h2>
            <p>
              Сайт зөвхөн HTTPS-ээр ажиллана. Нэвтрэх эрхийн токеныг таны хөтчийн дотоод санд (localStorage) хадгална —
              дундын компьютер ашигласан бол «Гарах» товчоор гарна уу. Бүртгэлгүй захиалсан бол тасалбараа дахин харах
              токен мөн тэнд хадгалагдах тул дундын компьютер дээр хөтчийн өгөгдлөө цэвэрлээрэй. Тэмцээний файлуудыг зөвхөн эрх бүхий хүмүүс татаж авна.
            </p>

            <h2>6. Таны эрх</h2>
            <p>
              Та өөрийн мэдээллийг харах, засуулах, устгуулах хүсэлтээ доорх хаягаар илгээж болно. Хүсэлтийг 14 хоногийн
              дотор шийдвэрлэнэ.
            </p>

            <h2>7. Холбоо барих</h2>
            <p>
              {ORGANIZER} · <a href={`mailto:${CONTACT.email}`}>{CONTACT.email}</a> ·{" "}
              <a href={`tel:${CONTACT.tel}`}>{CONTACT.phone}</a>
            </p>
            <p>
              Мөн <Link href="/terms">Үйлчилгээний нөхцөл</Link>-ийг уншина уу.
            </p>
          </>
        }
        en={
          <>
            <p>
              This policy explains what personal information {ORGANIZER_EN} (the “organizer”) collects through the{" "}
              {EVENT_NAME} event website, and how that information is used and stored.
            </p>

            <h2>1. Information we collect</h2>
            <ul>
              <li>Account: name, email address, phone number and password (passwords are stored only in hashed form).</li>
              <li>
                Tickets: order details, the payment code and amount, and the buyer&apos;s email address, phone number and name
                (including when you order without an account).
              </li>
              <li>
                Contest registration: team name, the team leader&apos;s email and phone number, members&apos; names,
                characters and fandoms, and the performance music and script files.
              </li>
              <li>Payments: the transfer description, amount, date and sender&apos;s name shown on the bank statement.</li>
              <li>Technical: IP address and request time (for security and to limit excessive attempts).</li>
            </ul>

            <h2>2. How we use it</h2>
            <ul>
              <li>To create accounts, verify email addresses with one-time codes and reset passwords.</li>
              <li>To issue tickets, send tickets with QR codes by email and check them at the entrance.</li>
              <li>To confirm contest registrations, reconcile fees and contact participants.</li>
              <li>To send important event notices (schedule, changes).</li>
            </ul>
            <p>We do not sell or pass on your information to third parties for advertising purposes.</p>

            <h2>3. Third-party services</h2>
            <p>
              We use email and SMS delivery providers to send verification codes and tickets. We share with them only what is
              needed to deliver the message (the email address or phone number and the message content). The map in the
              “Location” section is loaded from Google Maps.
            </p>

            <h2>4. How long we keep it</h2>
            <p>
              We keep the information until the event and the related settlements and financial reporting are complete. Apart
              from financial records that must be kept by law, we will delete your information at your request.
            </p>

            <h2>5. Security</h2>
            <p>
              The site works only over HTTPS. Login tokens are stored in your browser&apos;s local storage (localStorage). If
              you use a shared computer, please sign out with the “Log out” button. If you order without an account, a token that
              lets you view your ticket again is stored there too, so clear your browser data on a shared computer. Contest files can be downloaded only by
              authorized people.
            </p>

            <h2>6. Your rights</h2>
            <p>
              You can send a request to view, correct or delete your information to the address below. Requests are resolved
              within 14 days.
            </p>

            <h2>7. Contact</h2>
            <p>
              {ORGANIZER_EN} · <a href={`mailto:${CONTACT.email}`}>{CONTACT.email}</a> ·{" "}
              <a href={`tel:${CONTACT.tel}`}>{CONTACT.phone}</a>
            </p>
            <p>
              Please also read the <Link href="/terms">Terms of service</Link>.
            </p>
          </>
        }
      />
    </LegalPage>
  );
}
