import type { ReactNode } from "react";
import Link from "next/link";
import T from "@/components/T";
import {
  CONTACT, COPYRIGHT, COPYRIGHT_EN, EVENT_NAME, ORGANIZER, ORGANIZER_EN, img, localizeEvent, type EventInfo,
} from "@/lib/event";
import styles from "./Footer.module.css";

const svg = (children: ReactNode) => (
  <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor" aria-hidden="true">
    {children}
  </svg>
);

const SOCIAL_ICONS: Record<string, ReactNode> = {
  facebook: svg(<path d="M14 8.5V6.8c0-.8.5-1 1-1h2.2V2.1L14.2 2C10.9 2 10 4.4 10 6.4v2.1H7.5v3.8H10V22h4v-9.7h3l.5-3.8z" />),
  instagram: svg(
    <path d="M12 2.2c3.2 0 3.6 0 4.8.1 3.3.1 4.8 1.7 4.9 4.9.1 1.3.1 1.6.1 4.8s0 3.6-.1 4.8c-.1 3.2-1.7 4.8-4.9 4.9-1.3.1-1.6.1-4.8.1s-3.6 0-4.8-.1c-3.3-.1-4.8-1.7-4.9-4.9C2.2 15.6 2.2 15.2 2.2 12s0-3.6.1-4.8C2.4 3.9 3.9 2.4 7.2 2.3 8.4 2.2 8.8 2.2 12 2.2zm0 4.7a5.1 5.1 0 100 10.2 5.1 5.1 0 000-10.2zm0 8.4a3.3 3.3 0 110-6.6 3.3 3.3 0 010 6.6zm5.3-9.8a1.2 1.2 0 100 2.4 1.2 1.2 0 000-2.4z" />,
  ),
  youtube: svg(
    <path d="M23 7.5a3 3 0 00-2.1-2.1C19 5 12 5 12 5s-7 0-8.9.4A3 3 0 001 7.5 31 31 0 00.6 12 31 31 0 001 16.5a3 3 0 002.1 2.1C5 19 12 19 12 19s7 0 8.9-.4a3 3 0 002.1-2.1 31 31 0 00.4-4.5 31 31 0 00-.4-4.5zM9.8 15.1V8.9l5.4 3.1z" />,
  ),
  discord: svg(
    <path d="M20.3 4.4A19.8 19.8 0 0015.4 3l-.6 1.3a18.4 18.4 0 00-5.6 0L8.6 3a19.7 19.7 0 00-4.9 1.4C.6 9 0 13.5.3 18a19.9 19.9 0 006 3l1.3-2a12.9 12.9 0 01-2-1l.5-.4a14.2 14.2 0 0011.8 0l.5.4c-.6.4-1.3.7-2 1l1.3 2a19.8 19.8 0 006-3c.4-5.2-.8-9.7-3.4-13.6zM8.5 15.3c-1.2 0-2.1-1.1-2.1-2.4s.9-2.4 2.1-2.4 2.2 1.1 2.1 2.4c0 1.3-.9 2.4-2.1 2.4zm7 0c-1.2 0-2.1-1.1-2.1-2.4s.9-2.4 2.1-2.4 2.2 1.1 2.1 2.4c0 1.3-.9 2.4-2.1 2.4z" />,
  ),
  // Tribe-д түгээмэл icon байхгүй тул «нийгэмлэг» icon.
  tribe: svg(
    <path d="M12 4a3 3 0 110 6 3 3 0 010-6zM5 7a2.5 2.5 0 110 5 2.5 2.5 0 010-5zm14 0a2.5 2.5 0 110 5 2.5 2.5 0 010-5zM12 11.5c3 0 5 1.6 5 4.2V19H7v-3.3c0-2.6 2-4.2 5-4.2zM5 13c.6 0 1.1.1 1.6.2-.7.8-1.1 1.8-1.1 2.9V19H1v-2.6C1 14.4 2.7 13 5 13zm14 0c2.3 0 4 1.4 4 3.4V19h-4.5v-2.9c0-1.1-.4-2.1-1.1-2.9.5-.1 1-.2 1.6-.2z" />,
  ),
};

const lineIcon = (children: ReactNode) => (
  <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8"
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {children}
  </svg>
);

const place = (event: EventInfo) => (event.venueTBA ? event.when : `${event.when} · ${event.venue}`);

export default function Footer({ event }: { event: EventInfo }) {
  return (
    <footer className={styles.footer}>
      <div className={`container ${styles.top}`}>
        <div className={styles.left}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={img("badge.webp")} alt="" width={64} height={64} className={styles.badge} />
          <div>
            <span className={styles.label}><T mn="Зохион байгуулагч" en="Organizer" /></span>
            <strong className={styles.org}><T mn={ORGANIZER} en={ORGANIZER_EN} /></strong>
            <p className={styles.event}>
              {EVENT_NAME}
              <br />
              <T mn={place(event)} en={place(localizeEvent(event, "en"))} />
            </p>
          </div>
        </div>

        <div className={styles.right}>
          <span className={styles.label}><T mn="Холбоо барих" en="Contact" /></span>
          <a href={`tel:${CONTACT.tel}`} className={styles.contact}>
            {lineIcon(<path d="M5 4h4l2 5-2.5 1.5a11 11 0 005 5L15 13l5 2v4a2 2 0 01-2 2A16 16 0 013 6a2 2 0 012-2z" />)}
            {CONTACT.phone}
          </a>
          <a href={`mailto:${CONTACT.email}`} className={styles.contact}>
            {lineIcon(
              <>
                <rect x="3" y="5" width="18" height="14" rx="2" />
                <path d="M3 7l9 6 9-6" />
              </>,
            )}
            {CONTACT.email}
          </a>
          <div className={styles.socials}>
            {CONTACT.socials.map((s) => (
              <a key={s.kind} href={s.href} aria-label={s.label} target="_blank" rel="noopener noreferrer">
                {SOCIAL_ICONS[s.kind]}
              </a>
            ))}
          </div>
        </div>
      </div>

      <div className={styles.bottom}>
        <div className="container">
          <p><T mn={`${COPYRIGHT}. Бүх эрх хуулиар хамгаалагдсан.`} en={`${COPYRIGHT_EN}. All rights reserved.`} /></p>
          <p className={styles.legal}>
            <Link href="/privacy"><T mn="Нууцлалын бодлого" en="Privacy policy" /></Link>
            <span aria-hidden="true">·</span>
            <Link href="/terms"><T mn="Үйлчилгээний нөхцөл" en="Terms of service" /></Link>
          </p>
        </div>
      </div>
    </footer>
  );
}
