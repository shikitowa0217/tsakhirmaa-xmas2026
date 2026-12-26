import type { Metadata } from "next";
import { Suspense } from "react";
import SharedRegistration from "@/components/contest/SharedRegistration";
import T from "@/components/T";
import { OPEN_GRAPH } from "@/lib/openGraph";
import cs from "@/components/contest/Contest.module.css";
import styles from "../page.module.css";

export const metadata: Metadata = {
  title: "Багийн бүртгэл — Багийн косплей тэмцээн | Cosplay X-Mas with Tsakhirmaa",
  // Хувийн холбоос — хайлтын системд бүү оруул.
  robots: { index: false, follow: false },
  // og:url өгөхгүй: ?t=token-гүй хаяг руу заавал Facebook-ээр хуваалцсан холбоос ажиллахгүй болно.
  openGraph: OPEN_GRAPH,
};

export default function CosplayTeamPage() {
  return (
    <main className={`container ${styles.page}`}>
      <Suspense fallback={<div className={cs.card}><T mn="Ачаалж байна..." en="Loading..." /></div>}>
        <SharedRegistration slug="cosplay" />
      </Suspense>
    </main>
  );
}
