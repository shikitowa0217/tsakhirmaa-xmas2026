import Link from "next/link";
import type { ReactNode } from "react";
import T from "@/components/T";
import { EVENT_NAME, img, localizeEvent, type EventInfo } from "@/lib/event";
import { getEvent } from "@/lib/eventServer";
import styles from "./EventIntro.module.css";

const Icon = ({ children }: { children: ReactNode }) => (
  <svg viewBox="0 0 24 24" width="30" height="30" fill="none" stroke="currentColor" strokeWidth="1.8"
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {children}
  </svg>
);

const details = (event: EventInfo, en: EventInfo): { key: string; label: ReactNode; value: ReactNode; extra?: ReactNode; icon: ReactNode }[] => [
  {
    key: "name",
    label: <T mn="Өдөрлөгийн нэр" en="Event" />,
    value: EVENT_NAME,
    icon: (
      <Icon>
        <path d="M12 3l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.4 6.8 19.1l1-5.8L3.5 9.2l5.9-.9z" />
      </Icon>
    ),
  },
  {
    key: "date",
    label: <T mn="Огноо" en="Date" />,
    value: <T mn={event.dateLong} en={en.dateLong} />,
    extra: event.weekday && <T mn={event.weekday} en={en.weekday} />,
    icon: (
      <Icon>
        <rect x="3" y="5" width="18" height="16" rx="2" />
        <path d="M3 10h18M8 3v4M16 3v4" />
      </Icon>
    ),
  },
  {
    key: "time",
    label: <T mn="Цаг" en="Time" />,
    value: event.timeLabel,
    icon: (
      <Icon>
        <circle cx="12" cy="12" r="9" />
        <path d="M12 7v5l3 2" />
      </Icon>
    ),
  },
  {
    key: "venue",
    label: <T mn="Байршил" en="Location" />,
    value: <T mn={event.venue} en={en.venue} />,
    icon: (
      <Icon>
        <path d="M12 21s-7-6.2-7-11.5a7 7 0 0114 0C19 14.8 12 21 12 21z" />
        <circle cx="12" cy="9.5" r="2.5" />
      </Icon>
    ),
  },
];

export default async function EventIntro() {
  const event = await getEvent();
  return (
    <section className={styles.wrap} id="info" aria-label={EVENT_NAME}>
      <div className={styles.intro}>
        <div className={styles.brand}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={img("cosplay-xmas-full-logo.webp")} alt={EVENT_NAME} width={1510} height={456} className={styles.text} />
        </div>
        <p className={styles.lead}>
          <T
            mn="Цахирмаа Хавар НҮТББ-ийн зүгээс япон поп соёл, косплейд дуртай хүүхэд залуустайгаа хамт шинэ жил, зул сарын баяраа тэмдэглэхээр боллоо! Дуртай дүрдээ хувираад, найзуудаа дагуулаад хүрээд ирээрэй."
            en="Tsakhirmaa Haru NGO is celebrating Christmas and the New Year together with young fans of Japanese pop culture and cosplay! Dress up as your favorite character, bring your friends and join us."
          />
        </p>
        <div className={styles.actions}>
          <Link href="/tickets" className="btn btn-primary"><T mn="Тасалбар захиалах" en="Order tickets" /></Link>
          <Link href="/contest/cosplay" className="btn btn-ghost"><T mn="Косплэй тэмцээнд бүртгүүлэх" en="Register for the cosplay contest" /></Link>
        </div>
      </div>

      <dl className={styles.details}>
        {details(event, localizeEvent(event, "en")).map((d) => (
          <div key={d.key} className={styles.row}>
            <span className={styles.icon}>{d.icon}</span>
            <div>
              <dt>{d.label}</dt>
              <dd>
                {d.value}
                {d.extra && <span className={styles.extra}>{d.extra}</span>}
              </dd>
            </div>
          </div>
        ))}
      </dl>
    </section>
  );
}
