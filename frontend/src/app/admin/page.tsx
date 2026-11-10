import DashboardPage from "@/components/admin/pages/DashboardPage";

// Нэвтрэлтээс хамаардаг client хуудас тул instant-navigation шалгалтаас гаргана.
export const instant = false;

export default function Page() {
  return <DashboardPage />;
}
