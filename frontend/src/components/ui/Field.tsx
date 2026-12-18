"use client";

import type { ReactNode } from "react";
import { useLang } from "@/lib/lang";
import { trMsg } from "@/lib/messages";
import styles from "./Field.module.css";

export const fieldStyles = styles;

/** Шошго + input + алдааны мессеж. Алдаатай үед `data-invalid` тавигдана. */
export default function Field({ label, error, children }: { label: string; error?: string; children: ReactNode }) {
  const { lang } = useLang();
  return (
    <label className={styles.field} data-invalid={error ? "" : undefined}>
      <span>{label}</span>
      {children}
      {error && <small className={styles.error}>{trMsg(lang, error)}</small>}
    </label>
  );
}

export function FormError({ children }: { children?: ReactNode }) {
  const { lang } = useLang();
  if (!children) return null;
  return (
    <p className={styles.formError} role="alert">
      {typeof children === "string" ? trMsg(lang, children) : children}
    </p>
  );
}
