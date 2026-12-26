import type { Metadata } from "next";
import Image from "next/image";
import T from "@/components/T";
import { BASE_PATH, EVENT_NAME, SITE_URL, img } from "@/lib/event";
import { OPEN_GRAPH } from "@/lib/openGraph";
import styles from "./page.module.css";

/*
 * Домэйны үндэс (tsahirmaa-haru.com/) — хоёр сайт руу хуваасан эхлэл.
 * nginx `location = /`-ийг энд (/xmas2026/portal) дамжуулна (deploy/nginx). Local-д: http://localhost:3000/xmas2026/portal
 * One Piece TCG нь basePath-аас гадуур тусдаа Next app тул энгийн <a> холбоос.
 */
export const metadata: Metadata = {
  title: "Tsakhirmaa",
  description: "Cosplay X-Mas with Tsakhirmaa болон Tsakhirmaa Cup: One Piece Card Game.",
  // metadataBase нь /xmas2026/ тул үндсийг бүтэн URL-аар.
  alternates: { canonical: `${SITE_URL}/` },
  openGraph: { ...OPEN_GRAPH, siteName: "Tsakhirmaa", url: `${SITE_URL}/` },
};

export default function Portal() {
  return (
    <main className={styles.split}>
      <a href={`${BASE_PATH}/`} className={`${styles.panel} ${styles.xmas}`}>
        <Image
          src={img("cosplay_xmas_wide_clean.jpg")}
          alt=""
          fill
          priority
          sizes="(min-width: 768px) 65vw, 100vw"
          className={styles.bg}
        />
        <span className={styles.shade} aria-hidden />
        <span className={styles.content}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={img("cosplay-xmas-full-logo-white.webp")} alt={EVENT_NAME} className={styles.logo} width={1600} height={483} />
          <span className={styles.tagline}>
            <T mn="Анимэ, поп соёл, косплейн зул сарын өдөрлөг" en="An anime, pop culture & cosplay Christmas festival" />
          </span>
          <span className={styles.cta}>
            <T mn="Өдөрлөг рүү орох" en="Go to the event" /> <span aria-hidden>→</span>
          </span>
        </span>
      </a>

      <a href="/optcg" className={`${styles.panel} ${styles.optcg}`}>
        <Image
          src={img("optcg-luffy.webp")}
          alt=""
          fill
          priority
          sizes="(min-width: 768px) 65vw, 100vw"
          className={styles.bg}
        />
        <span className={styles.shade} aria-hidden />
        <span className={styles.content}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={img("optcg-logo.webp")}
            alt="Tsakhirmaa Cup: One Piece Card Game"
            className={`${styles.logo} ${styles.cupLogo}`}
            width={1850}
            height={466}
          />
          <span className={styles.tagline}>
            <T mn="One Piece Card Game-ийн тэмцээн" en="One Piece Card Game tournament" />
          </span>
          <span className={styles.cta}>
            <T mn="Тэмцээн рүү орох" en="Go to the tournament" /> <span aria-hidden>→</span>
          </span>
        </span>
      </a>
    </main>
  );
}
