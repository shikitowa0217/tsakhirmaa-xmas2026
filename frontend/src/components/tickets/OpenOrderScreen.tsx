"use client";

import { useRouter } from "next/navigation";
import { startTransition, useCallback, useEffect, type ReactNode } from "react";
import type { TicketOrder } from "@/lib/api";
import { useLang } from "@/lib/lang";
import { useFreshOrders } from "@/lib/orders";
import { currentOrder, toOrder, useOrderActions, type Order } from "@/lib/ticketOrders";
import s from "../landing/Section.module.css";
import { FormError } from "../ui/Field";
import { useHasPassed } from "./Countdown";
import { ClosedOrder, IssuedTicket } from "./SettledOrder";
import t from "./TicketOrder.module.css";

/** Манай серверээс захиалгын төлөвийг асуух давтамж (QPay руу хүсэлт явахгүй). */
const STATUS_POLL_MS = 3_000;

/** Захиалгын алхмууд. Товчоор шилждэг тул Link шиг өөрөө prefetch хийгдэхгүй. */
const STEPS = ["/tickets", "/tickets/checkout", "/tickets/my"];

export type AwaitingProps = {
  order: Order;
  onChange: (order: TicketOrder) => void;
  onLeave: () => void;
};

/** Одоогийн захиалгын төлөвт тохирох дэлгэц: `empty` — захиалгагүй, `awaiting` — төлбөр хүлээж буй. */
export default function OpenOrderScreen({
  empty,
  awaiting: Awaiting,
}: {
  empty: ReactNode;
  awaiting: (props: AwaitingProps) => ReactNode;
}) {
  const { t: tr } = useLang();
  const router = useRouter();
  const { state, reload, save, forget } = useFreshOrders();

  useEffect(() => STEPS.forEach((step) => router.prefetch(step)), [router]);

  const guestToken = (state.status === "loaded" && currentOrder(state.orders)?.guestToken) || null;
  const change = useCallback(
    (response: TicketOrder) => {
      const order = toOrder(response, guestToken);
      if (order.status !== "paid" || guestToken) return save(order);
      // Төлөгдсөн захиалга энэ хуудаснаас алга болохтой зэрэг «Миний тасалбар» нээгдэнэ — хооронд нь өөр дэлгэц анивчихгүй.
      startTransition(() => {
        save(order);
        router.push("/tickets/my");
      });
    },
    [guestToken, router, save],
  );

  if (state.status === "loading") return <div className={`${s.card} ${s.soon}`}>{tr("Ачаалж байна...", "Loading...")}</div>;
  if (state.status === "failed") return <OrdersFailed onRetry={reload} />;
  const order = currentOrder(state.orders);
  if (!order) return empty;

  const startOver = () =>
    startTransition(() => {
      forget(order);
      router.push("/tickets");
    });

  if (order.ticket) return <IssuedTicket order={order} ticket={order.ticket} onLeave={startOver} />;
  if (order.status !== "pending") return <ClosedOrder order={order} onLeave={startOver} />;
  return <PendingOrder key={order.payment_code} order={order} onChange={change} onLeave={startOver} awaiting={Awaiting} />;
}

export function OrdersFailed({ onRetry }: { onRetry: () => void }) {
  const { t: tr } = useLang();
  return (
    <div className={`${s.card} ${t.result}`}>
      <FormError>{tr("Таны захиалгын мэдээллийг ачаалж чадсангүй.", "Could not load your order.")}</FormError>
      <div className={t.resultActions}>
        <button type="button" className="btn btn-primary" onClick={onRetry}>
          {tr("Дахин оролдох", "Try again")}
        </button>
      </div>
    </div>
  );
}

function PendingOrder({
  order,
  onChange,
  onLeave,
  awaiting: Awaiting,
}: AwaitingProps & { awaiting: (props: AwaitingProps) => ReactNode }) {
  const { load } = useOrderActions(order);
  const timeIsUp = useHasPassed(order.deadline);

  useEffect(() => {
    let active = true;
    const checkStatus = async () => {
      if (document.visibilityState !== "visible") return;
      try {
        const current = await load();
        if (active && current && current.status !== "pending") onChange(current);
      } catch {
        // Сүлжээ тасарсан — дараагийн удаа дахин оролдоно.
      }
    };
    const timer = setInterval(checkStatus, STATUS_POLL_MS);
    // Банкны аппаас буцаж ирмэгц хүлээлгүй шалгана.
    document.addEventListener("visibilitychange", checkStatus);
    return () => {
      active = false;
      clearInterval(timer);
      document.removeEventListener("visibilitychange", checkStatus);
    };
  }, [load, onChange]);

  // Төлбөр орсон захиалга (can_cancel=false) хугацаа нь дууссан ч цуцлагдахгүй.
  if (timeIsUp && order.can_cancel) return <ClosedOrder order={order} onLeave={onLeave} />;
  return <Awaiting order={order} onChange={onChange} onLeave={onLeave} />;
}
