"use client";

import type { ReactNode } from "react";
import type { PaymentMethod } from "@/lib/api";
import { money } from "@/lib/format";
import { useLang } from "@/lib/lang";
import type { OpenOrder } from "@/lib/ticketOrders";
import s from "../landing/Section.module.css";
import Countdown from "./Countdown";
import t from "./OrderSummary.module.css";

/** Төлбөрийн хуудасны баруун тал: тасалбар, промо код, үнийн дүн, товчнууд, үлдсэн хугацаа. */
export default function OrderSummary({
  order,
  method,
  promo,
  actions,
}: {
  order: OpenOrder;
  method: PaymentMethod;
  promo: ReactNode;
  actions: ReactNode;
}) {
  const { t: tr } = useLang();
  const subtotal = order.unit_price * order.quantity;
  const fullPrice = Math.max(subtotal, (order.original_price ?? 0) * order.quantity);
  const qpayFee = method === "qpay" ? order.payment.qpay_surcharge : 0;

  return (
    <aside className={`${s.card} ${t.summary}`} aria-label={tr("Захиалгын мэдээлэл", "Order summary")}>
      <div className={t.item}>
        <strong>{tr(order.ticket_type_name, order.ticket_type_name_en)}</strong>
        <span className={t.quantity}>x{order.quantity}</span>
        <span className={t.itemPrice}>
          {fullPrice > subtotal && <s>{money(fullPrice)}</s>}
          <strong>{money(subtotal)}</strong>
        </span>
      </div>

      {promo}

      <dl className={t.prices}>
        <Row label={tr("Үнийн дүн", "Subtotal")} value={money(subtotal)} />
        {order.discount_amount > 0 && <Row label={tr("Промо кодын хөнгөлөлт", "Promo discount")} value={`−${money(order.discount_amount)}`} />}
        {qpayFee > 0 && <Row label={tr("QPay шимтгэл", "QPay fee")} value={money(qpayFee)} />}
        <div className={t.total}>
          <dt>{tr("Нийт", "Total")}</dt>
          <dd>{money(order.amount_due + qpayFee)}</dd>
        </div>
      </dl>

      {actions}

      <p className={t.countdown}>
        {order.payment_method === "bank"
          ? tr("Баталгаажих хугацаа дуусахад", "Time left to receive your transfer")
          : tr("Захиалга цуцлагдахад", "Order expires in")}
        <Countdown deadline={order.deadline} />
      </p>
    </aside>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  );
}
