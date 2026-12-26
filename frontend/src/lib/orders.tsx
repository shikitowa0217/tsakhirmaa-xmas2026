"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useAuth } from "./auth";
import { storeGuestToken } from "./guestOrder";
import { createGuestOrder, createOwnOrder, fetchGuestOrders, fetchOwnOrders, type Order } from "./ticketOrders";

export type OrdersState = { status: "loading" } | { status: "failed" } | { status: "loaded"; orders: Order[] };

type OrdersContextValue = {
  state: OrdersState;
  /** Серверээс дахин татна. Хариу иртэл өмнөх өгөгдөл харагдсаар байна. */
  reload: () => Promise<void>;
  /** Захиалга үүсгэнэ. Дэлгэцэнд гаргахдаа `save`-ийг хуудас шилжихтэй нь нэг transition-д дуудна. */
  create: (ticketTypeId: number, quantity: number) => Promise<Order>;
  save: (order: Order) => void;
  forget: (order: Order) => void;
  /** Цуцлах хүсэлтийг ард нь явуулна: хэрэглэгч хариуг нь хүлээхгүй, дараагийн `create`, `reload` хүлээнэ. */
  cancelInBackground: (order: Order, cancel: () => Promise<unknown>) => void;
};

/** `owner` — хэрэглэгчийн id, null бол зочин. Нэг хүний захиалга нөгөөд нь харагдахгүй. */
type Snapshot = { owner: number | null; state: OrdersState };

const LOADING: OrdersState = { status: "loading" };
const OrdersContext = createContext<OrdersContextValue | null>(null);

const ordersIn = ({ state }: Snapshot) => (state.status === "loaded" ? state.orders : []);

/** Хариу ирэх хугацаанаас болж countdown үсрэхгүйн тулд хугацаа нь өөрчлөгдөөгүй бол өмнөх deadline-ийг хадгална. */
function keepDeadline(order: Order, known: Order[]): Order {
  const before = known.find((o) => o.payment_code === order.payment_code);
  return before?.expires_at === order.expires_at ? { ...order, deadline: before.deadline } : order;
}

/**
 * Тасалбарын хуудсуудын (/tickets, /tickets/checkout, /tickets/my) дундын захиалга. Нэг хуудсанд авсан өгөгдөл
 * дараагийнхад шууд бэлэн байх тул шилжихэд дахин ачаалахыг хүлээхгүй, ард нь чимээгүй шинэчилнэ.
 */
export function OrdersProvider({ children }: { children: ReactNode }) {
  const { user, ready, authApi } = useAuth();
  const owner = user?.id ?? null;
  const [snapshot, setSnapshot] = useState<Snapshot>({ owner, state: LOADING });
  // Өөрчлөлт, ачаалалт бүрд нэмэгдэнэ: түүнээс өмнө илгээсэн хүсэлтийн хуучирсан хариуг хаяна.
  const revision = useRef(0);
  const cancelling = useRef<Promise<unknown>>(Promise.resolve());

  const reload = useCallback(async () => {
    await cancelling.current;
    const current = ++revision.current;
    let fetched: Order[] | null = null;
    try {
      fetched = await (owner === null ? fetchGuestOrders() : fetchOwnOrders(authApi));
    } catch {
      // Доор: өмнөх өгөгдөл байвал түүнийг, үгүй бол алдааг харуулна.
    }
    if (current !== revision.current) return;
    setSnapshot((prev) => {
      const isKnown = prev.owner === owner && prev.state.status === "loaded";
      if (!fetched) return isKnown ? prev : { owner, state: { status: "failed" } };
      const known = isKnown ? ordersIn(prev) : [];
      return { owner, state: { status: "loaded", orders: fetched.map((order) => keepDeadline(order, known)) } };
    });
  }, [owner, authApi]);

  const change = useCallback(
    (next: (orders: Order[]) => Order[]) => {
      revision.current += 1;
      setSnapshot((prev) => ({ owner, state: { status: "loaded", orders: next(prev.owner === owner ? ordersIn(prev) : []) } }));
    },
    [owner],
  );

  const create = useCallback(
    async (ticketTypeId: number, quantity: number) => {
      // Нэг хүнд нэг төлөгдөөгүй захиалга: өмнөх нь цуцлагдаж дуусаагүй бол шинийг backend авахгүй.
      await cancelling.current;
      return owner === null ? createGuestOrder(ticketTypeId, quantity) : createOwnOrder(authApi, ticketTypeId, quantity);
    },
    [owner, authApi],
  );

  const save = useCallback(
    (order: Order) =>
      change((orders) => {
        const isKnown = orders.some((o) => o.payment_code === order.payment_code);
        if (isKnown) return orders.map((o) => (o.payment_code === order.payment_code ? keepDeadline(order, orders) : o));
        // Зочин зөвхөн сүүлийн захиалгаа харна.
        return order.guestToken ? [order] : [order, ...orders];
      }),
    [change],
  );

  const forget = useCallback(
    (order: Order) => {
      if (order.guestToken) storeGuestToken(null);
      change((orders) => orders.filter((o) => o.payment_code !== order.payment_code));
    },
    [change],
  );

  const cancelInBackground = useCallback((order: Order, cancel: () => Promise<unknown>) => {
    // Цуцлагдаагүй бол зочны токеныг буцаана — дараагийн reload захиалгыг эргүүлж харуулна.
    cancelling.current = cancel().catch(() => order.guestToken && storeGuestToken(order.guestToken));
  }, []);

  const state = ready && snapshot.owner === owner ? snapshot.state : LOADING;
  const value = useMemo(
    () => ({ state, reload, create, save, forget, cancelInBackground }),
    [state, reload, create, save, forget, cancelInBackground],
  );
  return <OrdersContext.Provider value={value}>{children}</OrdersContext.Provider>;
}

export function useOrders() {
  const ctx = useContext(OrdersContext);
  if (!ctx) throw new Error("useOrders must be used inside OrdersProvider");
  return ctx;
}

/** Хуудас нээгдэх, нэвтрэх бүрд захиалгыг ард нь шинэчилнэ. */
export function useFreshOrders() {
  const { user, ready } = useAuth();
  const orders = useOrders();
  useEffect(() => {
    if (ready) void orders.reload();
    // reload нэвтрэлтийн token шинэчлэгдэхэд солигддог — дахин ачаалахгүй.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, user?.id]);
  return orders;
}
