"use client";

import { useEffect } from "react";
import { getLang, useLang } from "@/lib/lang";

/** Сонгосон хэлийг <html lang>-д тусгаж, LANG_SCRIPT-ийн нуусан хуудсыг ил гаргана. */
export default function LangSync() {
  const { lang } = useLang();
  useEffect(() => {
    // Hydrate-ийн эхний render сервертэй ижил (монгол) байдаг — жинхэнэ хэлээр дахин render хийхийг хүлээнэ.
    if (lang !== getLang()) return;
    const root = document.documentElement;
    root.lang = lang;
    root.removeAttribute("data-lang-pending");
  }, [lang]);
  return null;
}
