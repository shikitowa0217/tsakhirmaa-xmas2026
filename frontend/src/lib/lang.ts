"use client";

import { useSyncExternalStore } from "react";

/*
 * Сайтын хэл (MN/EN). Сонголт browser-т (localStorage) хадгалагдана; анхдагч нь монгол.
 *
 * Орчуулгыг монгол эхтэй нь зэрэгцүүлж бичнэ: `const { t } = useLang(); t("Нэвтрэх", "Log in")`.
 * Баазын талбарт ч мөн адил: `t(item.title, item.title_en)` — англи нь хоосон бол монголоороо харагдана.
 * Server component-д `<T mn="..." en="..." />` (components/T.tsx). Админ, /desk зөвхөн монголоор.
 *
 * Сервер үргэлж монголоор render хийдэг тул англи сонгосон хүнд монгол текст анивчихаас сэргийлж
 * layout-ын LANG_SCRIPT (lib/langScript.ts) хуудсыг hydrate болтол нууна, components/LangSync.tsx ил гаргана.
 */
export type Lang = "mn" | "en";

const STORAGE_KEY = "xmas2026.lang";
const listeners = new Set<() => void>();
let current: Lang | null = null;

export function getLang(): Lang {
  if (current === null) {
    try {
      current = localStorage.getItem(STORAGE_KEY) === "en" ? "en" : "mn";
    } catch {
      current = "mn"; // localStorage хаалттай — сонголт зөвхөн энэ хуудсанд үйлчилнэ
    }
  }
  return current;
}

export function setLang(lang: Lang) {
  current = lang;
  try {
    localStorage.setItem(STORAGE_KEY, lang);
  } catch {
    /* ignore */
  }
  listeners.forEach((fn) => fn());
}

function subscribe(fn: () => void) {
  // Өөр табд хэл солиход энд ч солигдоно.
  const onStorage = (e: StorageEvent) => {
    if (e.key !== STORAGE_KEY && e.key !== null) return;
    current = null;
    fn();
  };
  listeners.add(fn);
  window.addEventListener("storage", onStorage);
  return () => {
    listeners.delete(fn);
    window.removeEventListener("storage", onStorage);
  };
}

export const pick = (lang: Lang, mn: string, en?: string | null) => (lang === "en" && en ? en : mn);

export function useLang() {
  const lang = useSyncExternalStore(subscribe, getLang, () => "mn" as Lang);
  return { lang, t: (mn: string, en?: string | null) => pick(lang, mn, en) };
}
