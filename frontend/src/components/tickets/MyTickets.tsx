"use client";

import Link from "next/link";
import { useState } from "react";
import { ApiError, errorText, type TicketOrder } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateTime, money } from "@/lib/format";
import { useLang } from "@/lib/lang";
import { trMsg } from "@/lib/messages";
import { useFreshOrders } from "@/lib/orders";
import { toOrder } from "@/lib/ticketOrders";
import s from "../landing/Section.module.css";
import t from "./MyTickets.module.css";
import { OrdersFailed } from "./OpenOrderScreen";
import TicketQr from "./TicketQr";
import { useConfirm } from "@/components/ui/useConfirm";

/** Промо кодоор хөнгөлсөн бол: " (−6,000₮ · SNOW20)" — код нь хэлнээс үл хамаарна. */
const promoNote = (o: TicketOrder) => (o.discount_amount > 0 ? ` (−${money(o.discount_amount)} · ${o.promo_code})` : "");

function TransferInstructions({ order }: { order: TicketOrder }) {
  const { lang, t: tr } = useLang();
  const { bank, account_number, account_holder } = order.payment;
  return (
    <>
      {lang === "en" ? (
        <p>
          Transfer <strong>{money(order.amount_due)}</strong> to <strong>{trMsg(lang, bank)}</strong> {account_number} (
          {account_holder}) and write only <strong className={t.codeLine}>{order.payment_code}</strong> as the transfer
          description.
        </p>
      ) : (
        <p>
          <strong>{bank}</strong> {account_number} ({account_holder}) данс руу <strong>{money(order.amount_due)}</strong>{" "}
          шилжүүлж, гүйлгээний утгад зөвхөн <strong className={t.codeLine}>{order.payment_code}</strong> гэж бичнэ.
        </p>
      )}
      <p className={t.muted}>{tr("Төлбөр 2–3 цагийн дотор баталгаажна.", "Payments are confirmed within 2–3 hours.")}</p>
    </>
  );
}

export default function MyTickets() {
  const { user, ready, authApi, openAuth } = useAuth();
  const { lang, t: tr } = useLang();
  const [ask, confirmDialog] = useConfirm();
  const { state, reload, save } = useFreshOrders();
  const [error, setError] = useState("");
  const orders = user && state.status === "loaded" ? state.orders : null;

  const cancel = async (o: TicketOrder) => {
    if (!(await ask({
      title: tr("Захиалга цуцлах уу?", "Cancel this order?"),
      message: tr(`${o.payment_code} захиалга цуцлагдана.`, `Order ${o.payment_code} will be cancelled.`),
      confirmLabel: tr("Цуцлах", "Cancel order"),
      cancelLabel: tr("Болих", "Keep it"),
    }))) return;
    setError("");
    try {
      save(toOrder(await authApi<TicketOrder>(`/tickets/my/${o.payment_code}/cancel/`, { method: "POST" }), null));
    } catch (e) {
      setError(e instanceof ApiError ? (errorText(e.errors.detail) ?? "Алдаа гарлаа.") : "Алдаа гарлаа.");
    }
  };

  return (
    <section className={`container ${t.page}`} aria-labelledby="my-title">
      {confirmDialog}
      <div className={s.head}>
        <span className={s.eyebrow}>{tr("Тасалбар", "Tickets")}</span>
        <h1 id="my-title" className={s.title}>
          {tr("Миний тасалбар", "My tickets")}
        </h1>
      </div>

      {!ready && <div className={`${s.card} ${s.soon}`}>{tr("Ачаалж байна...", "Loading...")}</div>}
      {ready && !user && (
        <div className={`${s.card} ${t.empty}`}>
          <p>{tr("Тасалбараа харахын тулд нэвтэрнэ үү.", "Please log in to see your tickets.")}</p>
          <button type="button" className="btn btn-primary" onClick={() => openAuth("login")}>
            {tr("Нэвтрэх", "Log in")}
          </button>
          <p className={t.muted}>
            {tr("Нэвтрэхгүйгээр захиалсан тасалбар тань имэйлээр очсон. Захиалсан төхөөрөмж дээрээ бол", "If you ordered without logging in, your ticket was sent by email. On the device you ordered from, you can also see it on the")}{" "}
            <Link href="/tickets" className={t.link}>
              {tr("«Тасалбар захиалах»", "“Order tickets”")}
            </Link>{" "}
            {tr("хуудаснаас мөн харна.", "page.")}
          </p>
        </div>
      )}
      {user && state.status === "failed" && <OrdersFailed onRetry={reload} />}
      {user && state.status === "loading" && <div className={`${s.card} ${s.soon}`}>{tr("Ачаалж байна...", "Loading...")}</div>}
      {orders?.length === 0 && (
        <div className={`${s.card} ${t.empty}`}>
          <p>{tr("Танд захиалга алга.", "You have no orders.")}</p>
          <p className={t.muted}>
            {tr(
              "Захиалсан тасалбарын төлбөр 2–3 цагийн дотор баталгаажмагц энд QR кодтойгоо харагдана.",
              "Your ticket and its QR code will appear here once your payment is confirmed, within 2–3 hours.",
            )}
          </p>
          <Link href="/tickets" className="btn btn-primary">
            {tr("Тасалбар захиалах", "Order tickets")}
          </Link>
        </div>
      )}

      {error && <p className={t.muted} role="alert">{trMsg(lang, error)}</p>}
      <div className={t.list}>
        {orders?.map((o) => (
          <article key={o.payment_code} className={`${s.card} ${t.order} ${o.status === "cancelled" ? t.cancelled : ""}`}>
            <div className={t.info}>
              <span className={`${t.badge} ${t[o.status]}`}>{trMsg(lang, o.ticket ? o.ticket.status_label : o.status_label)}</span>
              <h2>
                {tr(o.ticket_type_name, o.ticket_type_name_en)} × {o.quantity}
              </h2>
              <p className={t.muted}>
                {o.is_gift
                  ? tr("🎁 Үнэгүй тасалбар", "🎁 Free ticket")
                  : o.status === "paid"
                    ? `${money(o.amount_due)}${promoNote(o)} · ${tr("Баталгаажсан", "Confirmed")} ${dateTime(o.paid_at)}`
                    : `${money(o.amount_due)}${promoNote(o)} · ${tr("Захиалсан", "Ordered")} ${dateTime(o.created_at)}`}
              </p>

              {o.status === "pending" && (
                <div className={t.pay}>
                  {o.payment_method === "bank" && <TransferInstructions order={o} />}
                  <p className={t.muted}>
                    {tr(
                      `${dateTime(o.expires_at)}-с өмнө төлбөр орохгүй бол захиалга автоматаар цуцлагдана.`,
                      `If we don't receive the payment before ${dateTime(o.expires_at)}, the order is cancelled automatically.`,
                    )}
                  </p>
                  <Link href="/tickets/checkout" className="btn btn-primary">
                    {o.payment_method === "bank" ? tr("Захиалгаа харах", "View order") : tr("Төлбөр төлөх", "Pay")}
                  </Link>
                  {o.can_cancel && (
                    <button type="button" className="btn btn-ghost" onClick={() => cancel(o)}>
                      {tr("Захиалга цуцлах", "Cancel order")}
                    </button>
                  )}
                </div>
              )}

              {o.status === "cancelled" && !o.ticket && o.expired && (
                // Хуулгыг оройтож оруулбал хугацаандаа төлсөн хүний захиалга түр цуцлагдсан харагдана — давхар төлүүлэхгүйн тулд.
                <p className={t.muted}>
                  {tr(
                    `Төлөх хугацаа (${dateTime(o.expires_at)}) дууссан тул захиалга цуцлагдсан. Хэрэв та энэ хугацаанаас өмнө ${o.payment_code} кодоор төлсөн бол дахин бүү төлөөрэй — төлбөр тань баталгаажмагц захиалга автоматаар сэргэж, тасалбар энд гарна. Төлөөгүй бол шинээр захиалж болно.`,
                    `The order was cancelled because the payment deadline (${dateTime(o.expires_at)}) passed. If you paid with code ${o.payment_code} before then, please do not pay again — once your payment is confirmed, the order is restored automatically and your ticket appears here. If you haven't paid, you can place a new order.`,
                  )}
                </p>
              )}

              {o.status === "cancelled" && !o.ticket && !o.expired && (
                <p className={t.muted}>
                  {tr(
                    "Захиалга цуцлагдсан. Шинээр захиалж болно.",
                    "The order was cancelled. You can place a new order.",
                  )}
                </p>
              )}

              {o.ticket && (
                <>
                  <p className={t.codeLine}>
                    {tr("Тасалбарын дугаар", "Ticket number")} <strong>{o.ticket.number}</strong>
                  </p>
                  <p className={t.muted}>
                    {tr(
                      `Үүдэнд QR кодоо уншуулж нэвтэрнэ. Нэг QR ${o.ticket.quantity} хүнд хүчинтэй — бусдад бүү дамжуулаарай.`,
                      `Show your QR code at the entrance. It is valid for ${o.ticket.quantity} ${o.ticket.quantity === 1 ? "person" : "people"} — please do not share it.`,
                    )}
                    {o.ticket.used_at && ` ${tr("Ашигласан", "Used")}: ${dateTime(o.ticket.used_at)}.`}
                  </p>
                </>
              )}

            </div>

            {o.ticket && (
              <div className={`${t.qr} ${o.ticket.status !== "active" ? t.used : ""}`}>
                <TicketQr value={o.ticket.qr} label={o.ticket.number} />
              </div>
            )}
          </article>
        ))}
      </div>
    </section>
  );
}
