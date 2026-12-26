import { OrdersProvider } from "@/lib/orders";

export default function TicketsLayout({ children }: LayoutProps<"/tickets">) {
  return <OrdersProvider>{children}</OrdersProvider>;
}
