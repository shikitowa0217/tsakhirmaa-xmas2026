"use client";

import type { ReactNode } from "react";
import type { PaymentMethod } from "@/lib/api";
import { money } from "@/lib/format";
import { useLang } from "@/lib/lang";
import type { OpenOrder } from "@/lib/ticketOrders";
import s from "../landing/Section.module.css";
import Countdown from "./Countdown";
import t from "./OrderSummary.module.css";

/**
 * Захиалгын мэдээлэл: тасалбар, промо код, үнийн дүн, товчнууд, үлдсэн хугацаа.
 * Компьютер дээр баруун талын нэг карт; утсан дээр хэсгүүд нь төлбөрийн хэрэгсэлтэй нэг баганад холилдоно (Checkout.module.css).
 */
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
      <div className={t.receipt}>
        <div className={t.item}>
          <strong>{tr(order.ticket_type_name, order.ticket_type_name_en)}</strong>
          <span className={t.quantity}>x{order.quantity}</span>
          <span className={t.itemPrice}>
            {fullPrice > subtotal && <s>{money(fullPrice)}</s>}
            <strong>{money(subtotal)}</strong>
          </span>
        </div>
        <dl className={t.prices}>
          <Row className={t.subtotal} label={tr("Үнийн дүн", "Subtotal")} value={money(subtotal)} />
          {order.discount_amount > 0 && (
            <Row label={tr("Промо кодын хөнгөлөлт", "Promo discount")} value={`−${money(order.discount_amount)}`} />
          )}
          {qpayFee > 0 && <Row label={tr("QPay шимтгэл", "QPay fee")} value={money(qpayFee)} />}
          <Row className={t.total} label={tr("Нийт төлөх дүн", "Total to pay")} value={money(order.amount_due + qpayFee)} />
        </dl>
      </div>

      <div className={t.promo}>{promo}</div>
      <div className={t.actions}>{actions}</div>

      <p className={t.countdown}>
        {order.payment_method === "bank"
          ? tr("Баталгаажих хугацаа дуусахад", "Time left to receive your transfer")
          : tr("Захиалга цуцлагдахад", "Order expires in")}
        <Countdown deadline={order.deadline} />
      </p>
    </aside>
  );
}

function Row({ label, value, className }: { label: string; value: string; className?: string }) {
  return (
    <div className={className}>
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  );
}
