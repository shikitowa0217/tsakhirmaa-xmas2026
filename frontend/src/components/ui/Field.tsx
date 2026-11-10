import type { ReactNode } from "react";
import styles from "./Field.module.css";

export const fieldStyles = styles;

/** Шошго + input + алдааны мессеж. Алдаатай үед `data-invalid` тавигдана. */
export default function Field({ label, error, children }: { label: string; error?: string; children: ReactNode }) {
  return (
    <label className={styles.field} data-invalid={error ? "" : undefined}>
      <span>{label}</span>
      {children}
      {error && <small className={styles.error}>{error}</small>}
    </label>
  );
}

export function FormError({ children }: { children?: ReactNode }) {
  if (!children) return null;
  return (
    <p className={styles.formError} role="alert">
      {children}
    </p>
  );
}
