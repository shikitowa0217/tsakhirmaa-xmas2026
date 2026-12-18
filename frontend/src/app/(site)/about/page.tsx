import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import T from "@/components/T";
import { ABOUT_ENABLED, CONTACT, EVENT_NAME, ORGANIZER, ORGANIZER_EN, img, localizeEvent } from "@/lib/event";
import { getEvent } from "@/lib/eventServer";
import styles from "./page.module.css";

export const metadata: Metadata = {
  title: "Бидний тухай | Cosplay X-Mas with Tsakhirmaa",
};

export default async function AboutPage() {
  // Түр нуусан үед хуудас олдохгүй (404).
  if (!ABOUT_ENABLED) notFound();
  const event = await getEvent();
  const en = localizeEvent(event, "en");
  const place = <T mn={event.address || event.venue} en={en.address || en.venue} />;
  return (
    <main className={`container ${styles.page}`}>
      <section className={styles.card}>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={img("badge.webp")} alt="" width={110} height={110} className={styles.badge} />
        <span className={styles.eyebrow}><T mn="Бидний тухай" en="About us" /></span>
        <h1><T mn={ORGANIZER} en={ORGANIZER_EN} /></h1>
        <p className={styles.soon}><T mn="Тун удахгүй..." en="Coming soon..." /></p>
        <dl className={styles.facts}>
          <div>
            <dt><T mn="Арга хэмжээ" en="Event" /></dt>
            <dd>{EVENT_NAME}</dd>
          </div>
          <div>
            <dt><T mn="Огноо" en="Date" /></dt>
            <dd>
              <T mn={event.when} en={en.when} />
            </dd>
          </div>
          <div>
            <dt><T mn="Байршил" en="Location" /></dt>
            <dd>
              {event.map ? (
                <a href={event.map.link} target="_blank" rel="noopener noreferrer">
                  {place}
                </a>
              ) : (
                place
              )}
            </dd>
          </div>
          <div>
            <dt><T mn="Холбоо барих" en="Contact" /></dt>
            <dd>
              <a href={`tel:${CONTACT.tel}`}>{CONTACT.phone}</a>
              <br />
              <a href={`mailto:${CONTACT.email}`}>{CONTACT.email}</a>
            </dd>
          </div>
        </dl>
        <Link href="/" className="btn btn-ghost">
          <T mn="← Нүүр хуудас" en="← Home" />
        </Link>
      </section>
    </main>
  );
}
