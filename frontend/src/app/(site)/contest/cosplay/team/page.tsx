import type { Metadata } from "next";
import { Suspense } from "react";
import SharedRegistration from "@/components/contest/SharedRegistration";
import T from "@/components/T";
import cs from "@/components/contest/Contest.module.css";
import styles from "../page.module.css";

export const metadata: Metadata = {
  title: "Багийн бүртгэл — Багийн косплей тэмцээн | Cosplay X-Mas with Tsakhirmaa",
  // Хувийн холбоос — хайлтын системд бүү оруул.
  robots: { index: false, follow: false },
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
