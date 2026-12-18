import type { ReactNode } from "react";
import Link from "next/link";
import T from "@/components/T";
import styles from "./Legal.module.css";

/** Нууцлалын бодлого, үйлчилгээний нөхцөл зэрэг текст хуудасны нийтлэг хүрээ. */
export default function LegalPage({ eyebrow, title, updated, children }: {
  eyebrow: ReactNode;
  title: ReactNode;
  updated: string;
  children: ReactNode;
}) {
  return (
    <main className={`container ${styles.page}`}>
      <article className={styles.card}>
        <span className={styles.eyebrow}>{eyebrow}</span>
        <h1>{title}</h1>
        <p className={styles.updated}><T mn="Сүүлд шинэчилсэн" en="Last updated" />: {updated}</p>
        {children}
        <p style={{ marginTop: 32 }}>
          <Link href="/" className="btn btn-ghost">
            <T mn="← Нүүр хуудас" en="← Home" />
          </Link>
        </p>
      </article>
    </main>
  );
}
