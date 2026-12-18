"use client";

import { setLang, useLang } from "@/lib/lang";
import styles from "./Header.module.css";

/** Нөгөө хэл рүү солих товч (монгол үед «EN», англи үед «MN»). */
export default function LangSwitch() {
  const { lang } = useLang();
  const next = lang === "en" ? "mn" : "en";
  const label = next === "en" ? "Switch to English" : "Монгол хэл рүү солих";
  return (
    <button type="button" className={styles.lang} lang={next} aria-label={label} title={label} onClick={() => setLang(next)}>
      {next.toUpperCase()}
    </button>
  );
}
