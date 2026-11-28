import FinancePage from "@/components/admin/pages/FinancePage";

// Нэвтрэлтээс хамаардаг client хуудас тул instant-navigation шалгалтаас гаргана.
export const instant = false;

export default function Page() {
  return <FinancePage />;
}
