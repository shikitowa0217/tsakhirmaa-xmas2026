import type { Metadata } from "next";
import ContestOverview from "@/components/contest/ContestOverview";
import styles from "./page.module.css";

export const metadata: Metadata = {
  title: "Багийн косплей тэмцээн | Cosplay X-Mas with Tsakhirmaa",
};

export default function CosplayContestPage() {
  return (
    <main className={`container ${styles.page}`}>
      <ContestOverview slug="cosplay" />
    </main>
  );
}
