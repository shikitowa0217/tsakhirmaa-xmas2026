import TicketsPage from "@/components/admin/pages/TicketsPage";

// Нэвтрэлтээс хамаардаг client хуудас тул instant-navigation шалгалтаас гаргана.
export const instant = false;

export default function Page() {
  return <TicketsPage />;
}
