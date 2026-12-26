"use client";

import { useMemo } from "react";
import { api, ApiError, type NewGuestOrder, type PaymentMethod, type StartedPayment, type TicketOrder } from "./api";
import { useAuth } from "./auth";
import { readGuestToken, storeGuestToken } from "./guestOrder";

export type Send = <T>(path: string, init?: RequestInit) => Promise<T>;

export type Order = TicketOrder & {
  /** Төлөх хугацаа дуусах мөч, энэ төхөөрөмжийн цагаар (Date.now()) */
  deadline: number;
  /** Зочны нууц токен. null — нэвтэрсэн хэрэглэгчийн захиалга */
  guestToken: string | null;
};

export const toOrder = (response: TicketOrder, guestToken: string | null): Order => ({
  ...response,
  guestToken,
  deadline: Date.now() + response.expires_in * 1000,
});

const post = (body?: object): RequestInit => ({ method: "POST", body: body && JSON.stringify(body) });

/** Хугацаа нь дууссан ч төлбөр орсон (can_cancel=false) захиалгыг backend цуцлахгүй — хүлээсээр байна. */
const isAwaitingPayment = (o: TicketOrder) => o.status === "pending" && (o.expires_in > 0 || !o.can_cancel);

/** Захиалгын хуудсанд харуулах нь: зочны захиалга (төлөгдсөн бол QR тасалбар нь), эсвэл өөрийн төлөгдөөгүй захиалга. */
export const currentOrder = (orders: Order[]) => orders.find((o) => o.guestToken !== null || isAwaitingPayment(o));

// ---------- Үүсгэх, татах ----------

export async function createOwnOrder(authApi: Send, ticketTypeId: number, quantity: number): Promise<Order> {
  return toOrder(await authApi<TicketOrder>("/tickets/orders/", post({ ticket_type: ticketTypeId, quantity })), null);
}

export async function createGuestOrder(ticketTypeId: number, quantity: number): Promise<Order> {
  const { guest_token, ...order } = await api<NewGuestOrder>(
    "/tickets/guest/orders/",
    post({ ticket_type: ticketTypeId, quantity }),
  );
  storeGuestToken(guest_token);
  return toOrder(order, guest_token);
}

/** Нэвтэрсэн хэрэглэгчийн бүх захиалга. Нэвтрэхээс өмнө зочноор эхлүүлсэн захиалга нь бүртгэлд нь шилжинэ. */
export async function fetchOwnOrders(authApi: Send): Promise<Order[]> {
  const token = readGuestToken();
  if (token) {
    try {
      await authApi(`/tickets/guest/orders/${token}/claim/`, post());
      storeGuestToken(null);
    } catch {
      // Зочны захиалга нь дууссан, эсвэл бүртгэлд нь төлөгдөөгүй захиалга байгаа.
    }
  }
  return (await authApi<TicketOrder[]>("/tickets/my/")).map((order) => toOrder(order, null));
}

/** Зочны энэ төхөөрөмж дээрх сүүлийн захиалга. */
export async function fetchGuestOrders(): Promise<Order[]> {
  const token = readGuestToken();
  if (!token) return [];
  try {
    return [toOrder(await api<TicketOrder>(`/tickets/guest/orders/${token}/`), token)];
  } catch (e) {
    // Сүлжээний алдаанд токеныг устгахгүй — төлсөн тасалбар нь алга болохгүй.
    if (!(e instanceof ApiError) || e.status !== 404) throw e;
    storeGuestToken(null);
    return [];
  }
}

// ---------- Захиалга дээрх үйлдлүүд ----------

export type Contact = Pick<TicketOrder, "full_name" | "phone" | "email">;

/** Нэвтэрсэн хэрэглэгч, зочин хоёрт ижил ажиллах үйлдлүүд. */
export function useOrderActions(order: Pick<Order, "payment_code" | "guestToken">) {
  const { authApi } = useAuth();
  const { payment_code: code, guestToken: token } = order;

  return useMemo(() => {
    const send: Send = token ? api : authApi;
    const path = token ? `/tickets/guest/orders/${token}` : `/tickets/my/${code}`;
    return {
      load: async () =>
        token
          ? api<TicketOrder>(`${path}/`)
          : (await authApi<TicketOrder[]>("/tickets/my/")).find((o) => o.payment_code === code),
      /** keepalive: хариуг нь хүлээлгүй хуудсыг хаасан ч хүсэлт явна. */
      cancel: () => send<TicketOrder>(`${path}/cancel/`, { ...post(), keepalive: true }),
      applyPromo: (promoCode: string) => send<TicketOrder>(`${path}/promo/`, post({ promo_code: promoCode })),
      /** Зочин холбоо барих мэдээллээ өгнө, арга нь үргэлж QPay. */
      pay: (method: PaymentMethod, contact: Contact) => send<StartedPayment>(`${path}/pay/`, post(token ? contact : { method })),
      checkPayment: () => send<TicketOrder>(`${path}/check-payment/`, post()),
    };
  }, [authApi, code, token]);
}

export type OrderActions = ReturnType<typeof useOrderActions>;
