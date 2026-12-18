import type { Metadata } from "next";
import Admin from "@/components/Admin";

export const metadata: Metadata = {
  title: "Зохион байгуулагч | Tsakhirmaa Cup",
  robots: { index: false, follow: false },
};

export default function AdminPage() {
  return <Admin />;
}
