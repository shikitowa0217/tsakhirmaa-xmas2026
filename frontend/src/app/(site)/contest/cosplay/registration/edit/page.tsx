import type { Metadata } from "next";
import ContestForm from "@/components/contest/ContestForm";
import styles from "../../page.module.css";

export const metadata: Metadata = {
  title: "Бүртгэл засах — Багийн косплей тэмцээн | Cosplay X-Mas with Tsakhirmaa",
};

export default function CosplayRegistrationEditPage() {
  return (
    <main className={`container ${styles.page}`}>
      <ContestForm slug="cosplay" edit />
    </main>
  );
}
