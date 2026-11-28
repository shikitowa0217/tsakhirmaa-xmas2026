"use client";

import { useLayoutEffect, useRef } from "react";
import { SITE_LABEL, type EventInfo } from "@/lib/event";
import styles from "./Hero.module.css";

/**
 * Огноо → байршил → хаяг. Байршлын фонтыг тааруулж огноотой яг ижил өргөнтэй болгоно,
 * олдсон хэмжээг --line-size болгон өгнө (хаягийн хэмжээ CSS-д түүнээс тооцогдоно).
 * JS ажиллахгүй үед CSS-ийн ойролцоо хэмжээгээрээ харагдана.
 */
export default function HeroInfo({ event }: { event: EventInfo }) {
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
  }, []);

  return (
    <div className={styles.info}>
      <time ref={dateRef} className={styles.date} dateTime={event.isoDate ?? undefined}>
        {event.dateShort}
      </time>
      <p ref={venueRef} className={styles.venue}>
        {event.venue}
      </p>
      <p className={styles.url}>
        {SITE_LABEL}
      </p>
    </div>
  );
}
