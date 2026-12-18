"use client";

import { useState } from "react";
import { useLang } from "@/lib/lang";
import styles from "./CopyCode.module.css";

/** Дарахад хуулагддаг код (төлбөрийн код, дансны дугаар г.м.). */
export default function CopyCode({ code, small, large }: { code: string; small?: boolean; large?: boolean }) {
  const [copied, setCopied] = useState(false);
  const { t } = useLang();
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
      title={t("Хуулах", "Copy")}
    >
      {code}
      <span aria-hidden="true">{copied ? "✓" : "⧉"}</span>
      <span className={styles.sr}>{copied ? t("Хуулагдлаа", "Copied") : t("Хуулах", "Copy")}</span>
    </button>
  );
}
