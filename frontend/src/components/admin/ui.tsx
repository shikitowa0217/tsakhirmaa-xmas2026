"use client";

import type { ReactNode } from "react";
import styles from "./admin.module.css";

export { styles as a };

const TONES: Record<string, string> = {
  pending: "warning",
  unpaid: "warning",
  unmatched: "warning",
  review: "serious",
  paid: "good",
  matched: "good",
  used: "info",
  expense: "neutral",
  cancelled: "neutral",
  ignored: "neutral",
};

export function Badge({ status, label }: { status: string; label: string }) {
  return <span className={`${styles.badge} ${styles[TONES[status] ?? "neutral"]}`}>{label}</span>;
}

export function PageHead({ title, sub, children }: { title: string; sub?: ReactNode; children?: ReactNode }) {
  return (
    <div className={styles.pageHead}>
      <div>
        <h1>{title}</h1>
        {sub && <p>{sub}</p>}
      </div>
      {children && <div className={styles.actions}>{children}</div>}
    </div>
  );
}

export function Stat({ label, value, sub, alert }: { label: string; value: ReactNode; sub?: ReactNode; alert?: boolean }) {
  return (
    <div className={`${styles.card} ${styles.stat} ${alert ? styles.alert : ""}`}>
      <span className={styles.statLabel}>{label}</span>
      <strong className={styles.statValue}>{value}</strong>
      {sub && <span className={styles.statSub}>{sub}</span>}
    </div>
  );
}

export function Pager({ page, count, pageSize = 50, onPage }: { page: number; count: number; pageSize?: number; onPage: (p: number) => void }) {
  const pages = Math.max(1, Math.ceil(count / pageSize));
  return (
    <div className={styles.pager}>
      <span>
        Нийт {count} · {page}/{pages}
      </span>
      <button type="button" className={`btn btn-ghost ${styles.small}`} disabled={page <= 1} onClick={() => onPage(page - 1)}>
        ← Өмнөх
      </button>
      <button type="button" className={`btn btn-ghost ${styles.small}`} disabled={page >= pages} onClick={() => onPage(page + 1)}>
        Дараах →
      </button>
    </div>
  );
}

export function Empty({ children = "Мэдээлэл алга." }: { children?: ReactNode }) {
  return <div className={styles.empty}>{children}</div>;
}
