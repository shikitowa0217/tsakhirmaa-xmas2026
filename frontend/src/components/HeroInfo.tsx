"use client";

import { useLayoutEffect, useRef } from "react";
import { SITE_LABEL, localizeEvent, type EventInfo } from "@/lib/event";
import { useLang } from "@/lib/lang";
import styles from "./Hero.module.css";

/**
 * Огноо → ✦ зураас → байршил → хаяг. Байршлын фонтыг тааруулж огноотой яг ижил өргөнтэй болгоно,
 * олдсон хэмжээг --line-size болгон өгнө.
 * JS ажиллахгүй үед CSS-ийн ойролцоо хэмжээгээрээ харагдана.
 */
export default function HeroInfo({ event: serverEvent }: { event: EventInfo }) {
  const { lang } = useLang();
  const event = localizeEvent(serverEvent, lang);
  const dateRef = useRef<HTMLTimeElement>(null);
  const venueRef = useRef<HTMLParagraphElement>(null);

  useLayoutEffect(() => {
    const date = dateRef.current;
    const venue = venueRef.current;
    const info = date?.parentElement;
    if (!date || !venue || !info) return;

    const fit = () => {
      info.style.removeProperty("--line-size");
      const ratio = date.offsetWidth / venue.offsetWidth;
      if (!Number.isFinite(ratio) || ratio <= 0) return;
      info.style.setProperty("--line-size", `${parseFloat(getComputedStyle(venue).fontSize) * ratio}px`);
    };

    fit();
    // Фонт ачаалагдсаны дараа болон постерын өргөн өөрчлөгдөхөд дахин тааруулна
    document.fonts?.ready.then(fit);
    const observer = new ResizeObserver(fit);
    observer.observe(info);
    return () => observer.disconnect();
    // Хэл солиход байршлын урт өөрчлөгдөх тул дахин тааруулна
  }, [event.venue, event.dateShort]);

  return (
    <div className={styles.info}>
      <time ref={dateRef} className={styles.date} dateTime={event.isoDate ?? undefined}>
        {event.dateShort}
      </time>
      <span className={styles.rule} aria-hidden="true">
        <svg viewBox="0 0 20 20" className={styles.sparkle}>
          <path d="M10 0 C10.8 7 13 9.2 20 10 C13 10.8 10.8 13 10 20 C9.2 13 7 10.8 0 10 C7 9.2 9.2 7 10 0Z" fill="currentColor" />
        </svg>
      </span>
      <p ref={venueRef} className={styles.venue}>
        {event.venue}
      </p>
      <p className={styles.url}>{SITE_LABEL}</p>
    </div>
  );
}
