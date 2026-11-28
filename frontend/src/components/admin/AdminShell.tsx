"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { useAuth } from "@/lib/auth";
import { EVENT_NAME, img } from "@/lib/event";
import styles from "./admin.module.css";

const NAV = [
  { href: "/admin", label: "Хянах самбар" },
  { href: "/admin/event", label: "Өдөрлөгийн мэдээлэл" },
  { href: "/admin/contests", label: "Тэмцээн" },
  { href: "/desk", label: "Бүртгэлийн самбар" },
  { href: "/admin/tickets", label: "Тасалбар" },
  { href: "/admin/program", label: "Хөтөлбөр" },
  { href: "/admin/faq", label: "Асуулт хариулт" },
  { href: "/admin/payments", label: "Төлбөр, хуулга" },
  { href: "/admin/expenses", label: "Зарлага" },
];

export default function AdminShell({ children }: { children: ReactNode }) {
  const { user, ready, openAuth, logout } = useAuth();
  const pathname = usePathname();

  if (!ready) return <div className={styles.gate}>Ачаалж байна...</div>;

  if (!user || !user.is_staff) {
    return (
      <div className={styles.gate}>
        <div>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={img("badge.svg")} alt="" width={80} height={80} />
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
    <div className={styles.shell}>
      <aside className={styles.side}>
        <Link href="/admin" className={styles.brand}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={img("badge.svg")} alt="" width={36} height={36} />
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
