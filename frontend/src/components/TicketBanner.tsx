"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import styles from "./TicketBanner.module.css";

/** Дэлгэцийн доод талд үргэлж харагдах «Тасалбар захиалга нээлттэй» зурвас. Тасалбарын хуудсан дээр нуугдана. */
export default function TicketBanner() {
  const pathname = usePathname();
  if (pathname.startsWith("/tickets")) return null;

  return (
    <>
      {/* Footer зурвасын ард далдлагдахгүйн тулд ижил өндөртэй зай */}
      <div className={styles.spacer} aria-hidden="true" />
      <aside className={styles.banner} aria-label="Тасалбар захиалга">
        <div className={styles.inner}>
          <p className={styles.title}>Тасалбар захиалга нээлттэй!</p>
          <Link href="/tickets" className={`btn btn-primary ${styles.cta}`}>
            Тасалбар захиалах
          </Link>
        </div>
      </aside>
    </>
  );
}
