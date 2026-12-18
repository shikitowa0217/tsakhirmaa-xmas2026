import type { Metadata } from "next";
import Link from "next/link";
import T from "@/components/T";
import LegalPage from "@/components/legal/LegalPage";
import { CONTACT, EVENT_NAME, ORGANIZER, ORGANIZER_EN } from "@/lib/event";

export const metadata: Metadata = {
  title: `Үйлчилгээний нөхцөл | ${EVENT_NAME}`,
  description: `${EVENT_NAME} сайт, тасалбар болон тэмцээний бүртгэлийн нөхцөл.`,
};

export default function TermsPage() {
  return (
    <LegalPage
      eyebrow={<T mn="Нөхцөл" en="Terms" />}
      title={<T mn="Үйлчилгээний нөхцөл" en="Terms of service" />}
      updated="2026.11.30"
    >
      <T
        mn={
          <>
            <p>
              Энэ сайтад бүртгүүлж, тасалбар захиалж эсвэл тэмцээнд бүртгүүлснээр та доорх нөхцөл болон{" "}
              <Link href="/privacy">Нууцлалын бодлого</Link>-г зөвшөөрсөнд тооцно. Сайтыг {ORGANIZER} ажиллуулдаг.
            </p>

            <h2>1. Бүртгэл</h2>
            <ul>
              <li>Үнэн зөв нэр, имэйл, утасны дугаар оруулна. Нэг хүн нэг бүртгэлтэй байна.</li>
              <li>Нууц үгээ бусдад дамжуулахгүй байх үүргийг та хүлээнэ.</li>
              <li>Хуурамч мэдээлэл ашигласан, сайтын хэвийн ажиллагаанд саад учруулсан бүртгэлийг хааж болно.</li>
            </ul>

            <h2>2. Тасалбар</h2>
            <ul>
              <li>Захиалга нь төлбөр (зөв гүйлгээний утгатай) баталгаажсаны дараа хүчинтэй болно.</li>
              <li>Тасалбарын QR код нэг удаа уншигдана. QR кодоо бусадтай хуваалцахгүй байна уу.</li>
              <li>Тасалбарын үнэ, хүчинтэй хугацаа, нэг захиалгад авах дээд тоог тасалбарын хуудсанд заана.</li>
              <li>Төлбөр буцаах асуудлыг зохион байгуулагчтай холбогдон тухай бүр шийдвэрлэнэ.</li>
            </ul>

            <h2>3. Тэмцээн</h2>
            <ul>
              <li>Тэмцээнд оролцох нөхцөл, хугацаа, хураамж, шагналыг тухайн тэмцээний удирдамжид заасны дагуу мөрдөнө.</li>
              <li>
                Байршуулсан ая, зохиолын эрхийг та эзэмшдэг эсвэл ашиглах зөвшөөрөлтэй байх ёстой. Зохион байгуулагч эдгээрийг
                зөвхөн тэмцээнийг зохион байгуулах зорилгоор ашиглана.
              </li>
            </ul>

            <h2>4. Өдөрлөгийн өдөр</h2>
            <p>
              Арга хэмжээний дотоод журам, аюулгүй байдлын шаардлагыг дагаж мөрдөнө. Өдөрлөгийн үеэр авсан зураг, бичлэгийг
              зохион байгуулагч сурталчилгааны зорилгоор ашиглаж болно.
            </p>

            <h2>5. Өөрчлөлт</h2>
            <p>
              Хөтөлбөр, хуваарь, нөхцөлд өөрчлөлт орвол энэ сайт болон манай сошиал хуудсуудаар мэдэгдэнэ.
            </p>

            <h2>6. Холбоо барих</h2>
            <p>
              <a href={`mailto:${CONTACT.email}`}>{CONTACT.email}</a> · <a href={`tel:${CONTACT.tel}`}>{CONTACT.phone}</a>
            </p>
          </>
        }
        en={
          <>
            <p>
              By creating an account, ordering tickets or registering for a contest on this site, you agree to the terms below
              and to the <Link href="/privacy">Privacy policy</Link>. The site is operated by {ORGANIZER_EN}.
            </p>

            <h2>1. Accounts</h2>
            <ul>
              <li>Provide your real name, email address and phone number. Each person may have one account.</li>
              <li>You are responsible for not sharing your password with others.</li>
              <li>Accounts that use false information or disrupt the normal operation of the site may be closed.</li>
            </ul>

            <h2>2. Tickets</h2>
            <ul>
              <li>An order becomes valid once the payment (with the correct transfer description) is confirmed.</li>
              <li>A ticket&apos;s QR code can be scanned once. Please do not share your QR code with others.</li>
              <li>Ticket prices, validity periods and the maximum quantity per order are shown on the ticket page.</li>
              <li>Refunds are decided case by case. Please contact the organizer.</li>
            </ul>

            <h2>3. Contests</h2>
            <ul>
              <li>The conditions, deadlines, fees and prizes of each contest are those stated in its guidelines.</li>
              <li>
                You must own the rights to the music and script you upload, or have permission to use them. The organizer will
                use them only for the purpose of running the contest.
              </li>
            </ul>

            <h2>4. On the day of the event</h2>
            <p>
              You must follow the event&apos;s house rules and safety requirements. The organizer may use photos and videos
              taken during the event for promotional purposes.
            </p>

            <h2>5. Changes</h2>
            <p>
              Any changes to the program, schedule or terms will be announced on this site and on our social media pages.
            </p>

            <h2>6. Contact</h2>
            <p>
              <a href={`mailto:${CONTACT.email}`}>{CONTACT.email}</a> · <a href={`tel:${CONTACT.tel}`}>{CONTACT.phone}</a>
            </p>
          </>
        }
      />
    </LegalPage>
  );
}
