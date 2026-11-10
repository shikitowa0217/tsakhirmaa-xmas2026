import type { Metadata } from "next";
import MyTickets from "@/components/tickets/MyTickets";

export const metadata: Metadata = {
  title: "Миний тасалбар | Cosplay X-Mas",
};

export default function MyTicketsPage() {
  return (
    <main>
      <MyTickets />
    </main>
  );
}
