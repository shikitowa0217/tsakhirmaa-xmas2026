"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, type ReactNode } from "react";
import type { TicketOrder } from "@/lib/api";
import { useLang } from "@/lib/lang";
import { useOpenOrder, useOrderActions, type OpenOrder } from "@/lib/ticketOrders";
import s from "../landing/Section.module.css";
import { FormError } from "../ui/Field";
import { useHasPassed } from "./Countdown";
import { ClosedOrder, IssuedTicket } from "./SettledOrder";
import t from "./TicketOrder.module.css";

/** Манай серверээс захиалгын төлөвийг асуух давтамж (QPay руу хүсэлт явахгүй). */
const STATUS_POLL_MS = 5_000;

export type AwaitingProps = {
  order: OpenOrder;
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
  const { state, update, reload, leave } = useOpenOrder();

  const startOver = useCallback(() => {
    leave();
    router.push("/tickets");
  }, [leave, router]);

  const isGuest = state.status === "found" && state.order.guestToken !== null;
  const change = useCallback(
    (order: TicketOrder) => {
      if (order.status === "paid" && !isGuest) router.push("/tickets/my");
      else update(order);
    },
    [isGuest, router, update],
  );

  if (state.status === "loading") return <div className={`${s.card} ${s.soon}`}>{tr("Ачаалж байна...", "Loading...")}</div>;
  if (state.status === "none") return empty;
  if (state.status === "failed") {
    return (
      <div className={`${s.card} ${t.result}`}>
        <FormError>{tr("Таны захиалгын мэдээллийг ачаалж чадсангүй.", "Could not load your order.")}</FormError>
        <div className={t.resultActions}>
          <button type="button" className="btn btn-primary" onClick={reload}>
            {tr("Дахин оролдох", "Try again")}
          </button>
        </div>
      </div>
    );
  }

  const { order } = state;
  if (order.ticket) return <IssuedTicket order={order} ticket={order.ticket} onLeave={startOver} />;
  if (order.status !== "pending") return <ClosedOrder order={order} onLeave={startOver} />;
  return <PendingOrder key={order.payment_code} order={order} onChange={change} onLeave={startOver} awaiting={Awaiting} />;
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
