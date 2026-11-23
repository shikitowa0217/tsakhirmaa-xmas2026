"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { ApiError, errorText, type TicketOrder } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateTime, money } from "@/lib/format";
import s from "../landing/Section.module.css";
import t from "./MyTickets.module.css";
import TicketQr from "./TicketQr";
import { useConfirm } from "@/components/ui/useConfirm";

export default function MyTickets() {
  const { user, ready, authApi, openAuth } = useAuth();
  const [ask, confirmDialog] = useConfirm();
  const [orders, setOrders] = useState<TicketOrder[] | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(() => {
    authApi<TicketOrder[]>("/tickets/my/")
      .then(setOrders)
      .catch(() => setOrders([]));
  }, [authApi]);

  useEffect(() => {
    if (user) load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.id]);

  const cancel = async (o: TicketOrder) => {
    if (!(await ask({ title: "Захиалга цуцлах уу?", message: `${o.payment_code} захиалга цуцлагдана.`, confirmLabel: "Цуцлах" }))) return;
    setError("");
    try {
      await authApi(`/tickets/my/${o.payment_code}/cancel/`, { method: "POST" });
      load();
    } catch (e) {
      setError(e instanceof ApiError ? (errorText(e.errors.detail) ?? "Алдаа гарлаа.") : "Алдаа гарлаа.");
    }
  };

  return (
    <section className={`container ${t.page}`} aria-labelledby="my-title">
      {confirmDialog}
      <div className={s.head}>
        <span className={s.eyebrow}>Тасалбар</span>
        <h1 id="my-title" className={s.title}>
          Миний тасалбар
        </h1>
      </div>

      {!ready && <div className={`${s.card} ${s.soon}`}>Ачаалж байна...</div>}
      {ready && !user && (
        <div className={`${s.card} ${t.empty}`}>
          <p>Тасалбараа харахын тулд нэвтэрнэ үү.</p>
          <button type="button" className="btn btn-primary" onClick={() => openAuth("login")}>
            Нэвтрэх
          </button>
        </div>
      )}
      {user && orders === null && <div className={`${s.card} ${s.soon}`}>Ачаалж байна...</div>}
      {user && orders?.length === 0 && (
        <div className={`${s.card} ${t.empty}`}>
          <p>Танд захиалга алга.</p>
          <p className={t.muted}>Захиалсан тасалбарын төлбөр 2–3 цагийн дотор баталгаажмагц энд QR кодтойгоо харагдана.</p>
          <Link href="/tickets" className="btn btn-primary">
            Тасалбар захиалах
          </Link>
        </div>
      )}

      {error && <p className={t.muted} role="alert">{error}</p>}
      <div className={t.list}>
        {orders?.map((o) => (
          <article key={o.payment_code} className={`${s.card} ${t.order} ${o.status === "cancelled" ? t.cancelled : ""}`}>
            <div className={t.info}>
              <span className={`${t.badge} ${t[o.status]}`}>{o.ticket ? o.ticket.status_label : o.status_label}</span>
              <h2>
                {o.ticket_type_name} × {o.quantity}
              </h2>
              <p className={t.muted}>
                {o.is_gift
                  ? "🎁 Үнэгүй тасалбар"
                  : o.status === "paid"
                    ? `${money(o.amount_due)} · Баталгаажсан ${dateTime(o.paid_at)}`
                    : `${money(o.amount_due)} · Захиалсан ${dateTime(o.created_at)}`}
              </p>

              {o.status === "pending" && (
                <div className={t.pay}>
                  <p>
                    <strong>{o.payment.bank}</strong> {o.payment.account_number} ({o.payment.account_holder}) данс руу{" "}
                    <strong>{money(o.amount_due)}</strong> шилжүүлж, гүйлгээний утгад зөвхөн{" "}
                    <strong className={t.codeLine}>{o.payment_code}</strong> гэж бичнэ.
                  </p>
                  <p className={t.muted}>
                    {dateTime(o.expires_at)}-с өмнө төлбөр орохгүй бол захиалга автоматаар цуцлагдана. Төлбөр 2–3 цагийн
                    дотор баталгаажна.
                  </p>
                  {o.can_cancel && (
                    <button type="button" className="btn btn-ghost" onClick={() => cancel(o)}>
                      Захиалга цуцлах
                    </button>
                  )}
                </div>
              )}

              {o.status === "cancelled" && !o.ticket && (
                <p className={t.muted}>Төлбөр хугацаандаа ороогүй эсвэл цуцалсан. Шинээр захиалж болно.</p>
              )}

              {o.ticket && (
                <>
                  <p className={t.codeLine}>
                    Тасалбарын дугаар <strong>{o.ticket.number}</strong>
                  </p>
                  <p className={t.muted}>
                    Үүдэнд QR кодоо уншуулж нэвтэрнэ. Нэг QR {o.ticket.quantity} хүнд хүчинтэй — бусдад бүү дамжуулаарай.
                    {o.ticket.used_at && ` Ашигласан: ${dateTime(o.ticket.used_at)}.`}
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
