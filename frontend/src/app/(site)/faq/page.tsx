import type { Metadata } from "next";
import FaqSection from "@/components/landing/FaqSection";
import styles from "./page.module.css";

export const metadata: Metadata = {
  title: "Асуулт хариулт | Cosplay X-Mas with Tsakhirmaa",
};

export default function FaqPage() {
  return (
    <main className={styles.page}>
      <FaqSection heading="h1" />
    </main>
  );
}
