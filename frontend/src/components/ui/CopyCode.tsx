"use client";

import { useState } from "react";
import styles from "./CopyCode.module.css";

/** Дарахад хуулагддаг код (төлбөрийн код, дансны дугаар г.м.). */
export default function CopyCode({ code, small, large }: { code: string; small?: boolean; large?: boolean }) {
  const [copied, setCopied] = useState(false);
  return (
    <button
      type="button"
      className={`${styles.code} ${small ? styles.small : ""} ${large ? styles.large : ""}`}
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(code);
          setCopied(true);
          setTimeout(() => setCopied(false), 1500);
        } catch {
          /* хуулах эрхгүй бол хэрэглэгч гараар хуулна */
        }
      }}
      title="Хуулах"
    >
      {code}
      <span aria-hidden="true">{copied ? "✓" : "⧉"}</span>
      <span className={styles.sr}>{copied ? "Хуулагдлаа" : "Хуулах"}</span>
    </button>
  );
}
