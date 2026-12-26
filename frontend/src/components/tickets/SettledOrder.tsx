"use client";

import { useConfirm } from "@/components/ui/useConfirm";
import type { TicketOrder } from "@/lib/api";
import { API_URL } from "@/lib/event";
import { dateTime } from "@/lib/format";
import { useLang } from "@/lib/lang";
import { trMsg } from "@/lib/messages";
import s from "../landing/Section.module.css";
import g from "./SettledOrder.module.css";
import t from "./TicketOrder.module.css";
import TicketQr from "./TicketQr";

/** Зочны төлөгдсөн захиалга: QR тасалбар. `onLeave` — энэ захиалгыг орхиж, шинээр захиална. */
export function IssuedTicket({
  order,
  ticket,
  onLeave,
}: {
  order: TicketOrder;
  ticket: NonNullable<TicketOrder["ticket"]>;
  onLeave: () => void;
}) {
  const { lang, t: tr } = useLang();
  const [ask, confirmDialog] = useConfirm();
  const valid = ticket.status === "active";

  const orderAgain = async () => {
    const confirmed = await ask({
      title: tr("Шинээр захиалах уу?", "Place a new order?"),
      message: tr(
        `Энэ тасалбарын QR дэлгэцээс арилна. QR тань ${order.email} хаягт илгээгдсэн — эхлээд хүлээн авснаа шалгаарай.`,
        `This ticket's QR code will no longer be shown here. It was sent to ${order.email} — please check that you received it first.`,
      ),
      confirmLabel: tr("Шинээр захиалах", "New order"),
      cancelLabel: tr("Болих", "Go back"),
    });
    if (confirmed) onLeave();
  };

  return (
    <div className={`${s.card} ${t.result}`}>
      {confirmDialog}
      <div role="status">
        <span className={s.eyebrow}>{trMsg(lang, ticket.status_label)}</span>
        <h2 className={t.formTitle}>
          {valid
            ? tr("Төлбөр баталгаажлаа. Тасалбар тань бэлэн!", "Payment confirmed. Your ticket is ready!")
            : tr("Таны тасалбар", "Your ticket")}
        </h2>
      </div>

      <div className={g.ticket}>
        <div className={valid ? undefined : g.inactive}>
          <TicketQr value={ticket.qr} label={ticket.number} size={240} />
        </div>
        <div className={g.info}>
          <span className={g.number}>{ticket.number}</span>
          <strong>
            {tr(order.ticket_type_name, order.ticket_type_name_en)} × {order.quantity}
          </strong>
          <p>
            {tr(
              `Үүдэнд энэ QR кодыг уншуулж нэвтэрнэ. Нэг QR ${ticket.quantity} хүнд хүчинтэй — бусдад бүү дамжуулаарай.`,
              `Show this QR code at the entrance. It is valid for ${ticket.quantity} ${ticket.quantity === 1 ? "person" : "people"} — please do not share it.`,
            )}
          </p>
          <p>
            {tr("Тасалбарыг", "The ticket is also sent to")} <b>{order.email}</b>
            {tr(
              " хаяг руу мөн илгээнэ. Имэйл ирээгүй бол Spam хавтсаа шалгаарай.",
              ". If it hasn't arrived, please check your Spam folder.",
            )}
          </p>
        </div>
      </div>

      <div className={t.resultActions}>
        {valid && (
          <a className="btn btn-primary" href={`${API_URL}/tickets/qr/${ticket.qr}/`} download={`ticket-${ticket.number}.png`}>
            {tr("QR татах", "Download QR")}
          </a>
        )}
        <button type="button" className="btn btn-ghost" onClick={orderAgain}>
          {tr("Дахин тасалбар захиалах", "Order more tickets")}
        </button>
      </div>
    </div>
  );
}

/** Цуцлагдсан, эсвэл төлөх хугацаа нь дууссан захиалга. */
export function ClosedOrder({ order, onLeave }: { order: TicketOrder; onLeave: () => void }) {
  const { t: tr } = useLang();
  const timeIsUp = order.expired || order.status === "pending";
  // «Төлбөр төлөх» дараагүй бол төлсөн байх боломжгүй.
  const mayHavePaid = timeIsUp && order.payment_method !== "";
  return (
    <div className={`${s.card} ${t.result}`}>
      <h2 className={t.formTitle}>
        {timeIsUp ? tr("Төлөх хугацаа дууслаа", "The payment time has run out") : tr("Захиалга цуцлагдсан", "Order cancelled")}
      </h2>
      {mayHavePaid && (
        <p className={t.who}>
          {tr(
            `Төлөх хугацаа (${dateTime(order.expires_at)}) дууссан. Хэрэв та төлсөн бол дахин бүү төлөөрэй — төлбөр баталгаажмагц QR тасалбар `,
            `The payment deadline (${dateTime(order.expires_at)}) has passed. If you have already paid, please do not pay again — once the payment is confirmed, your QR ticket is sent to `,
          )}
          <strong>{order.email}</strong>
          {tr(" хаяг руу очно.", ".")}
        </p>
      )}
      <div className={t.resultActions}>
        <button type="button" className="btn btn-primary" onClick={onLeave}>
          {tr("Шинээр захиалах", "Place a new order")}
        </button>
      </div>
    </div>
  );
}
