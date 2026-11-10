import ExpensesPage from "@/components/admin/pages/ExpensesPage";

// Нэвтрэлтээс хамаардаг client хуудас тул instant-navigation шалгалтаас гаргана.
export const instant = false;

export default function Page() {
  return <ExpensesPage />;
}
