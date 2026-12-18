"use client";

import Link from "next/link";
import { useAuth } from "@/lib/auth";
import { setLang, useLang } from "@/lib/lang";
import Logo from "./Logo";
import s from "./Site.module.css";

export default function Header() {
  const { user, ready, openAuth, logout } = useAuth();
  const { lang, t } = useLang();
  const next = lang === "en" ? "mn" : "en";
  return (
    <header className={s.header}>
      <Link href="/" className={s.brand}><Logo size="small" /></Link>
      <div className={s.account}>
        {user && (user.is_staff || user.is_contest_manager) && (
          <Link href="/admin" className={s.headLink}>{t("Самбар", "Organizer")}</Link>
        )}
        {user && <span className={s.userName}>{user.full_name || user.email}</span>}
        {ready && (
          <button type="button" className={s.headLink} onClick={() => (user ? logout() : openAuth("login"))}>
            {user ? t("Гарах", "Log out") : t("Нэвтрэх", "Log in")}
          </button>
        )}
        <button
          type="button"
          className={s.lang}
          lang={next}
          aria-label={next === "en" ? "Switch to English" : "Монгол хэл рүү солих"}
          onClick={() => setLang(next)}
        >
          {next.toUpperCase()}
        </button>
      </div>
    </header>
  );
}
