"use client";

import { useCallback } from "react";
import { useConfirm } from "@/components/ui/useConfirm";
import { api, type QPayInvoice, type TicketOrder } from "@/lib/api";
import { API_URL } from "@/lib/event";
import { dateTime } from "@/lib/format";
import { fetchGuestOrder } from "@/lib/guestOrder";
import { useLang } from "@/lib/lang";
import { trMsg } from "@/lib/messages";
import s from "../landing/Section.module.css";
import { FormError } from "../ui/Field";
import g from "./GuestOrder.module.css";
import QPayPanel from "./QPayPanel";
import t from "./TicketOrder.module.css";
import TicketQr from "./TicketQr";
import { useCancelOrder } from "./useCancelOrder";

type GuestOrderProps = {
  order: TicketOrder;
  token: string;
  /** Төлбөр хүлээхээ больсон (төлөгдсөн, цуцлагдсан) захиалга. */
  onChanged: (order: TicketOrder) => void;
  /** Энэ захиалгыг орхиж, шинээр захиална. */
  onLeave: () => void;
};

/** Нэвтрэхгүйгээр хийсэн захиалга: QPay төлбөр → төлөгдмөгц энэ дэлгэц дээр QR тасалбар. */
export default function GuestOrder(props: GuestOrderProps) {
  const { order, onLeave } = props;
  if (order.ticket) return <IssuedTicket order={order} ticket={order.ticket} onLeave={onLeave} />;
  if (order.status === "pending") return <GuestPayment {...props} />;
  return <ClosedOrder order={order} onLeave={onLeave} />;
}

function GuestPayment({ order, token, onChanged, onLeave }: GuestOrderProps) {
  const { t: tr } = useLang();
  const { cancel, busy, error, dialog } = useCancelOrder({
    code: order.payment_code,
    request: () => api(`/tickets/guest/orders/${token}/cancel/`, { method: "POST" }),
    onCancelled: onLeave,
  });
  const openInvoice = useCallback(() => api<QPayInvoice>(`/payments/qpay/guest/${token}/`, { method: "POST" }), [token]);
  const loadOrder = useCallback(() => fetchGuestOrder(token), [token]);
  const showSettled = useCallback((settled?: TicketOrder) => settled && onChanged(settled), [onChanged]);

  return (
    <div className={`${s.card} ${t.result}`}>
      {dialog}
      <div>
        <span className={s.eyebrow}>{tr("Төлбөр хүлээгдэж байна", "Awaiting payment")}</span>
        <h2 className={t.formTitle}>
          {tr(order.ticket_type_name, order.ticket_type_name_en)} × {order.quantity}
        </h2>
      </div>

      <QPayPanel order={order} openInvoice={openInvoice} loadOrder={loadOrder} onSettled={showSettled} />

      <div className={t.notice} role="status">
        <strong>
          {tr(`${dateTime(order.expires_at)}-с өмнө төлнө үү.`, `Please pay before ${dateTime(order.expires_at)}.`)}
        </strong>
        <span>
          {tr(
            "Төлмөгц QR тасалбар тань энэ хуудсанд шууд гарч, мөн",
            "As soon as you pay, your QR ticket appears on this page and is also sent to",
          )}{" "}
          <b>{order.email}</b>
          {tr(
            " хаяг руу илгээгдэнэ. Имэйл буруу бол захиалгаа цуцлаад дахин захиална уу.",
            ". If the email is wrong, please cancel the order and place it again.",
          )}
        </span>
      </div>

      <FormError>{error}</FormError>
      {order.can_cancel && (
        <div className={t.resultActions}>
          <button type="button" className="btn btn-ghost" onClick={cancel} disabled={busy}>
            {tr("Захиалга цуцлах", "Cancel order")}
          </button>
        </div>
      )}
    </div>
  );
}

function IssuedTicket({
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

function ClosedOrder({ order, onLeave }: { order: TicketOrder; onLeave: () => void }) {
  const { t: tr } = useLang();
  return (
    <div className={`${s.card} ${t.result}`}>
      <h2 className={t.formTitle}>{tr("Захиалга цуцлагдсан", "Order cancelled")}</h2>
      {order.expired && (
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
