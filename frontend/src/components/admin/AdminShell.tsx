"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useSyncExternalStore, type ReactNode } from "react";
import { useAuth } from "@/lib/auth";
import { EVENT_NAME, img } from "@/lib/event";
import styles from "./admin.module.css";

const NAV = [
  { href: "/admin", label: "Хянах самбар" },
  { href: "/admin/event", label: "Үндсэн мэдээлэл" },
  { href: "/admin/program", label: "Хөтөлбөр" },
  { href: "/admin/tickets", label: "Тасалбар" },
  { href: "/admin/contests", label: "Тэмцээн" },
  { href: "/admin/faq", label: "Асуулт хариулт" },
  { href: "/admin/finance", label: "Санхүү" },
];

// ---------- Цайвар / бараан загвар (браузерт хадгална) ----------
type Theme = "light" | "dark";
const THEME_KEY = "admin-theme";
const themeListeners = new Set<() => void>();
let memoryTheme: Theme = "light";

function readTheme(): Theme {
  try {
    return localStorage.getItem(THEME_KEY) === "dark" ? "dark" : "light";
  } catch {
    return memoryTheme;
  }
}

function subscribeTheme(cb: () => void) {
  themeListeners.add(cb);
  window.addEventListener("storage", cb);
  return () => {
    themeListeners.delete(cb);
    window.removeEventListener("storage", cb);
  };
}

function setTheme(theme: Theme) {
  memoryTheme = theme;
  try {
    localStorage.setItem(THEME_KEY, theme);
  } catch {
    // Хадгалах боломжгүй (private горим г.м.) — энэ хуудсанд л үйлчилнэ.
  }
  themeListeners.forEach((cb) => cb());
}

function useTheme(): Theme {
  return useSyncExternalStore(subscribeTheme, readTheme, () => "light");
}

export default function AdminShell({ children }: { children: ReactNode }) {
  const { user, ready, openAuth, logout } = useAuth();
  const pathname = usePathname();
  const theme = useTheme();

  if (!ready)
    return (
      <div className={styles.gate} data-theme={theme}>
        Ачаалж байна...
      </div>
    );

  if (!user || !user.is_staff) {
    return (
      <div className={styles.gate} data-theme={theme}>
        <div>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={img("badge.webp")} alt="" width={80} height={80} />
          <h1>Удирдлагын хэсэг</h1>
          <p className={styles.muted}>
            {user ? "Танд энэ хэсэгт хандах эрх байхгүй байна." : "Үргэлжлүүлэхийн тулд админ эрхтэй бүртгэлээрээ нэвтэрнэ үү."}
          </p>
          {user ? (
            <button type="button" className="btn btn-ghost" onClick={logout}>
              Өөр бүртгэлээр нэвтрэх
            </button>
          ) : (
            <button type="button" className="btn btn-primary" onClick={() => openAuth("login")}>
              Нэвтрэх
            </button>
          )}
          <Link href="/" className={styles.muted}>
            ← Сайт руу буцах
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className={styles.shell} data-theme={theme}>
      <aside className={styles.side}>
        <Link href="/admin" className={styles.brand}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={img("badge.webp")} alt="" width={36} height={36} />
          <span>
            {EVENT_NAME}
            <small>Удирдлага</small>
          </span>
        </Link>
        <nav className={styles.nav} aria-label="Админ цэс">
          {NAV.map((item) => (
            <Link key={item.href} href={item.href} aria-current={pathname === item.href ? "page" : undefined}>
              {item.label}
            </Link>
          ))}
        </nav>
        <button
          type="button"
          className={styles.themeToggle}
          onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
          aria-label={theme === "dark" ? "Цайвар загвар руу шилжих" : "Бараан загвар руу шилжих"}
        >
          {theme === "dark" ? "☀ Цайвар" : "☾ Бараан"}
        </button>
        <div className={styles.sideFoot}>
          <span>{user.full_name || user.email}</span>
          <Link href="/">← Сайт руу</Link>
          <button type="button" className={styles.linkBtn} onClick={logout}>
            Гарах
          </button>
        </div>
      </aside>
      <main className={styles.main}>{children}</main>
    </div>
  );
}
