"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useLang } from "@/lib/lang";
import styles from "./TicketBanner.module.css";

/** Дэлгэцийн доод талд үргэлж харагдах «Тасалбар захиалга нээлттэй» зурвас. Тасалбарын хуудсан дээр нуугдана. */
export default function TicketBanner() {
  const pathname = usePathname();
  const { t } = useLang();
  if (pathname.startsWith("/tickets")) return null;

  return (
    <>
      {/* Footer зурвасын ард далдлагдахгүйн тулд ижил өндөртэй зай */}
      <div className={styles.spacer} aria-hidden="true" />
      <aside className={styles.banner} aria-label={t("Тасалбар захиалга", "Ticket orders")}>
        <div className={styles.inner}>
          <p className={styles.title}>{t("Тасалбар захиалга нээлттэй!", "Tickets are now on sale!")}</p>
          <Link href="/tickets" className={`btn btn-primary ${styles.cta}`}>
            {t("Тасалбар захиалах", "Order tickets")}
          </Link>
        </div>
      </aside>
    </>
  );
}
