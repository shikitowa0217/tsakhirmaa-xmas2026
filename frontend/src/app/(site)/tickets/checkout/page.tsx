import type { Metadata } from "next";
import CheckoutPage from "@/components/tickets/Checkout";

export const metadata: Metadata = {
  title: "Төлбөр төлөх | Cosplay X-Mas with Tsakhirmaa",
};

export default function TicketCheckoutPage() {
  return (
    <main>
      <CheckoutPage />
    </main>
  );
}
