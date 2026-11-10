import PaymentsPage from "@/components/admin/pages/PaymentsPage";

// Нэвтрэлтээс хамаардаг client хуудас тул instant-navigation шалгалтаас гаргана.
export const instant = false;

export default function Page() {
  return <PaymentsPage />;
}
