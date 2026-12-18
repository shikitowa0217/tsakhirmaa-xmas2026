"use client";

import type { ReactNode } from "react";
import { useLang } from "@/lib/lang";

/** Server component-д хэлний сонголттой текст: `<T mn="Байршил" en="Location" />`. Англи нь хоосон бол монгол. */
export default function T({ mn, en }: { mn: ReactNode; en: ReactNode }) {
  const { lang } = useLang();
  return <>{lang === "en" && en ? en : mn}</>;
}
