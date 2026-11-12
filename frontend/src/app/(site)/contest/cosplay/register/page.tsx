import type { Metadata } from "next";
import ContestForm from "@/components/contest/ContestForm";
import styles from "../page.module.css";

export const metadata: Metadata = {
  title: "Бүртгүүлэх — Багийн косплей тэмцээн | Cosplay X-Mas with Tsakhirmaa",
};

export default function CosplayRegisterPage() {
  return (
    <main className={`container ${styles.page}`}>
      <ContestForm slug="cosplay" />
    </main>
  );
}
