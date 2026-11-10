import type { Metadata } from "next";
import TicketOrderPage from "@/components/tickets/TicketOrder";

export const metadata: Metadata = {
  title: "Тасалбар захиалах | Cosplay X-Mas",
};

export default function TicketsPage() {
  return (
    <main>
      <TicketOrderPage />
    </main>
  );
}
