"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { useAuth } from "@/lib/auth";
import HashLink from "./HashLink";
import { EVENT_NAME, NAV, SOON, img, type EventInfo } from "@/lib/event";
import styles from "./Header.module.css";

export default function Header({ event }: { event: EventInfo }) {
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const [menu, setMenu] = useState(false);
  const { user, ready, openAuth, logout } = useAuth();
  const barRef = useRef<HTMLDivElement>(null);

  // Header-ийн эзэлдэг өндрийг --header-h болгож, Hero үлдсэн зайнд голлоно.
  // Цэс нээгдэхэд үсрэхгүйн тулд зөвхөн дээд мөрийг (bar) хэмжинэ.
  useEffect(() => {
    const bar = barRef.current;
    if (!bar) return;
    const root = document.documentElement;
    const update = () => root.style.setProperty("--header-h", `${Math.ceil(bar.getBoundingClientRect().bottom)}px`);
    update();
    const ro = new ResizeObserver(update);
    ro.observe(bar);
    window.addEventListener("resize", update);
    return () => {
      ro.disconnect();
      window.removeEventListener("resize", update);
    };
  }, []);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <header className={`${styles.header} ${scrolled ? styles.scrolled : ""} ${open ? styles.open : ""}`}>
      <div className={styles.bar} ref={barRef}>
        <Link href="/" className={styles.brand} onClick={() => setOpen(false)} aria-label={EVENT_NAME}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={img("cosplay-xmas-full-logo-white.webp")} alt={EVENT_NAME} className={styles.logo} width={1600} height={483} />
          <span className={styles.divider} aria-hidden="true" />
          <span className={styles.meta}>
            {event.dateTBA ? (
              <span>{SOON}</span>
            ) : (
              <>
                <span>
                  {event.dateLabel} <span className={styles.dim}>· {event.timeLabel}</span>
                </span>
                {!event.venueTBA && <span className={styles.venue}>{event.venue}</span>}
              </>
            )}
          </span>
        </Link>

        <nav className={styles.nav} aria-label="Үндсэн цэс">
          {NAV.map((item) => (
            <HashLink key={item.href} href={item.href} onClick={() => setOpen(false)}>
              {item.label}
            </HashLink>
          ))}
          {ready && !user && (
            <button
              type="button"
              className={`btn btn-primary ${styles.cta}`}
              onClick={() => {
                setOpen(false);
                openAuth("login");
              }}
            >
              Нэвтрэх
            </button>
          )}
          {user && (
            <div className={styles.user}>
              <button
                type="button"
                className={`btn btn-ghost ${styles.cta}`}
                aria-expanded={menu}
                onClick={() => setMenu((v) => !v)}
              >
                <span className={styles.avatar}>{(user.full_name || user.email)[0].toUpperCase()}</span>
                {user.full_name || user.email}
              </button>
              {menu && (
                <div className={styles.menu}>
                  <span className={styles.menuEmail}>{user.email}</span>
                  <span className={styles.menuEmail}>{user.phone}</span>
                  <Link href="/tickets/my" className={styles.menuLink} onClick={() => { setMenu(false); setOpen(false); }}>
                    Миний тасалбар
                  </Link>
                  <Link href="/contest/cosplay/registration" className={styles.menuLink} onClick={() => { setMenu(false); setOpen(false); }}>
                    Тэмцээний бүртгэл
                  </Link>
                  {(user.is_staff || user.is_contest_manager) && (
                    <Link href="/desk" className={styles.menuLink} onClick={() => { setMenu(false); setOpen(false); }}>
                      Бүртгэл хариуцах самбар
                    </Link>
                  )}
                  <button
                    type="button"
                    className={styles.menuLink}
                    onClick={() => {
                      openAuth("reset");
                      setMenu(false);
                      setOpen(false);
                    }}
                  >
                    Нууц үг солих
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      logout();
                      setMenu(false);
                      setOpen(false);
                    }}
                  >
                    Гарах
                  </button>
                </div>
              )}
            </div>
          )}
        </nav>

        <button
          type="button"
          className={styles.burger}
          aria-label="Цэс"
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
        >
          <span />
          <span />
          <span />
        </button>
      </div>
    </header>
  );
}
