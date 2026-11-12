import type { Metadata } from "next";
import RegistrationDetail from "@/components/contest/RegistrationDetail";
import styles from "../page.module.css";

export const metadata: Metadata = {
  title: "Миний бүртгэл — Багийн косплей тэмцээн | Cosplay X-Mas with Tsakhirmaa",
};

export default function CosplayRegistrationPage() {
  return (
    <main className={`container ${styles.page}`}>
      <RegistrationDetail slug="cosplay" />
    </main>
  );
}
