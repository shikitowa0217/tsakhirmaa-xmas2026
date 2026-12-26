"use client";

import { useCallback, useLayoutEffect, useMemo, useState } from "react";
import { api, ApiError, type NewGuestOrder, type PaymentMethod, type QPayInvoice, type TicketOrder } from "./api";
import { useAuth } from "./auth";
import { readGuestToken, storeGuestToken } from "./guestOrder";

type Send = <T>(path: string, init?: RequestInit) => Promise<T>;

/** Төлбөр хүлээж буй, эсвэл энэ төхөөрөмж дээрх зочны захиалга. */
export type OpenOrder = TicketOrder & {
  /** Төлөх хугацаа дуусах мөч, энэ төхөөрөмжийн цагаар (Date.now()) */
  deadline: number;
  /** Зочны нууц токен. null — нэвтэрсэн хэрэглэгчийн захиалга */
  guestToken: string | null;
};

const opened = (order: TicketOrder, guestToken: string | null): OpenOrder => ({
  ...order,
  guestToken,
  deadline: Date.now() + order.expires_in * 1000,
});

const post = (body?: object): RequestInit => ({ method: "POST", body: body && JSON.stringify(body) });

/** Хугацаа нь дууссан ч төлбөр орсон (can_cancel=false) захиалгыг backend цуцлахгүй — хүлээсээр байна. */
export const isAwaitingPayment = (o: TicketOrder) => o.status === "pending" && (o.expires_in > 0 || !o.can_cancel);

// ---------- Захиалга үүсгэх ----------

export function useCreateOrder() {
  const { user, authApi } = useAuth();
  return useCallback(
    async (ticketTypeId: number, quantity: number) => {
      const body = { ticket_type: ticketTypeId, quantity };
      if (user) {
        await authApi<TicketOrder>("/tickets/orders/", post(body));
      } else {
        storeGuestToken((await api<NewGuestOrder>("/tickets/guest/orders/", post(body))).guest_token);
      }
    },
    [user, authApi],
  );
}

// ---------- Одоогийн захиалга ----------

async function findOwnOrder(authApi: Send): Promise<OpenOrder | null> {
  const token = readGuestToken();
  if (token) {
    try {
      const claimed = await authApi<TicketOrder>(`/tickets/guest/orders/${token}/claim/`, post());
      storeGuestToken(null);
      return opened(claimed, null);
    } catch {
      // Зочны захиалга нь дууссан, эсвэл бүртгэлд нь төлөгдөөгүй захиалга байгаа — доорх жагсаалтаас харна.
    }
  }
  const pending = (await authApi<TicketOrder[]>("/tickets/my/")).find(isAwaitingPayment);
  return pending ? opened(pending, null) : null;
}

async function findGuestOrder(): Promise<OpenOrder | null> {
  const token = readGuestToken();
  if (!token) return null;
  try {
    return opened(await api<TicketOrder>(`/tickets/guest/orders/${token}/`), token);
  } catch (e) {
    // Сүлжээний алдаанд токеныг устгахгүй — төлсөн тасалбар нь алга болохгүй.
    if (!(e instanceof ApiError) || e.status !== 404) throw e;
    storeGuestToken(null);
    return null;
  }
}

export type OpenOrderState =
  | { status: "loading" }
  | { status: "failed" }
  | { status: "none" }
  | { status: "found"; order: OpenOrder };

/** Нэвтэрсэн хэрэглэгчийн төлөгдөөгүй захиалга, эсвэл зочны сүүлийн захиалга. Нэвтрэхэд зочны захиалга дагаж шилжинэ. */
export function useOpenOrder() {
  const { user, ready, authApi } = useAuth();
  const [state, setState] = useState<OpenOrderState>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);

  // Next.js хуудсыг солиход хуучин хуудсыг устгалгүй нуудаг (Activity). Буцаж ирэхэд хуучирсан захиалга
  // анивчихгүйн тулд нуугдахаас нь өмнө (layout effect-ийн cleanup) төлөвийг цэвэрлэнэ.
  useLayoutEffect(() => {
    if (!ready) return;
    let active = true;
    (user ? findOwnOrder(authApi) : findGuestOrder())
      .then((order): OpenOrderState => (order ? { status: "found", order } : { status: "none" }))
      .catch((): OpenOrderState => ({ status: "failed" }))
      .then((next) => active && setState(next));
    return () => {
      active = false;
      setState({ status: "loading" });
    };
    // authApi нэвтрэлтийн token шинэчлэгдэхэд солигддог — захиалгыг дахин ачаалахгүй.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, user?.id, attempt]);

  const reload = useCallback(() => setAttempt((n) => n + 1), []);

  const update = useCallback((order: TicketOrder) => {
    setState((prev) => (prev.status === "found" ? { status: "found", order: opened(order, prev.order.guestToken) } : prev));
  }, []);

  /** Энэ захиалгыг орхино: зочны төхөөрөмжөөс токеныг нь устгана. */
  const leave = useCallback(() => {
    storeGuestToken(null);
    setState({ status: "none" });
  }, []);

  return { state, update, reload, leave };
}

// ---------- Захиалга дээрх үйлдлүүд ----------

export type Contact = Pick<TicketOrder, "full_name" | "phone" | "email">;

/** Нэвтэрсэн хэрэглэгч, зочин хоёрт ижил ажиллах үйлдлүүд. */
export function useOrderActions(order: Pick<OpenOrder, "payment_code" | "guestToken">) {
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
      cancel: () => send<TicketOrder>(`${path}/cancel/`, post()),
      applyPromo: (promoCode: string) => send<TicketOrder>(`${path}/promo/`, post({ promo_code: promoCode })),
      /** Зочин холбоо барих мэдээллээ өгнө, арга нь үргэлж QPay. */
      pay: (method: PaymentMethod, contact: Contact) => send<TicketOrder>(`${path}/pay/`, post(token ? contact : { method })),
      openInvoice: () => send<QPayInvoice>(`/payments/qpay/${token ? `guest/${token}` : `orders/${code}`}/`, post()),
      checkPayment: () => send<TicketOrder>(`${path}/check-payment/`, post()),
    };
  }, [authApi, code, token]);
}

export type OrderActions = ReturnType<typeof useOrderActions>;
