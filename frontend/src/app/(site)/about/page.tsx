import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ABOUT_ENABLED, CONTACT, EVENT, MAP, VENUE_TBA, ORGANIZER, img } from "@/lib/event";
import styles from "./page.module.css";

export const metadata: Metadata = {
  title: "Бидний тухай | Cosplay X-Mas with Tsakhirmaa",
};

export default function AboutPage() {
  // Түр нуусан үед хуудас олдохгүй (404).
  if (!ABOUT_ENABLED) notFound();
  return (
    <main className={`container ${styles.page}`}>
      <section className={styles.card}>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={img("badge.svg")} alt="" width={110} height={110} className={styles.badge} />
        <span className={styles.eyebrow}>Бидний тухай</span>
        <h1>{ORGANIZER}</h1>
        <p className={styles.soon}>Тун удахгүй...</p>
        <dl className={styles.facts}>
          <div>
            <dt>Арга хэмжээ</dt>
            <dd>{EVENT.name}</dd>
          </div>
          <div>
            <dt>Огноо</dt>
            <dd>
              {EVENT.when}
            </dd>
          </div>
          <div>
            <dt>Байршил</dt>
            <dd>
              {VENUE_TBA || !MAP ? (
                EVENT.address || EVENT.venue
              ) : (
                <a href={MAP.link} target="_blank" rel="noopener noreferrer">
                  {EVENT.address || EVENT.venue}
                </a>
              )}
            </dd>
          </div>
          <div>
            <dt>Холбоо барих</dt>
            <dd>
              <a href={`tel:${CONTACT.tel}`}>{CONTACT.phone}</a>
              <br />
              <a href={`mailto:${CONTACT.email}`}>{CONTACT.email}</a>
            </dd>
          </div>
        </dl>
        <Link href="/" className="btn btn-ghost">
          ← Нүүр хуудас
        </Link>
      </section>
    </main>
  );
}
