"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ApiError, errorText, promoDiscount, type ApiErrors, type PromoCheck, type TicketOrder, type TicketType } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateTime, money } from "@/lib/format";
import { useLang } from "@/lib/lang";
import { trMsg } from "@/lib/messages";
import { useEvent } from "@/lib/useEvent";
import s from "../landing/Section.module.css";
import CopyCode from "../ui/CopyCode";
import { FormError, fieldStyles } from "../ui/Field";
import PaymentMethodPicker, { type PaymentMethod } from "./PaymentMethodPicker";
import QPayPanel from "./QPayPanel";
import t from "./TicketOrder.module.css";
import { useConfirm } from "@/components/ui/useConfirm";

/** Тасалбар захиалах хуудас (/tickets). Зөвхөн нэвтэрсэн хэрэглэгч, нэг хүнд нэг төлөгдөөгүй захиалга. */
export default function TicketOrderPage() {
  const { data, error } = useEvent();
  const { t: tr } = useLang();
  const { user, ready, authApi } = useAuth();
  const types = data?.ticket_types ?? [];
  const [selected, setSelected] = useState<TicketType | null>(null);
  // undefined — ачаалж байна, null — төлөгдөөгүй захиалга алга.
  const [pending, setPending] = useState<TicketOrder | null | undefined>(undefined);

  const loadPending = useCallback(() => {
    authApi<TicketOrder[]>("/tickets/my/")
      .then((list) => setPending(list.find((o) => o.status === "pending") ?? null))
      .catch(() => setPending(null));
  }, [authApi]);

  useEffect(() => {
    if (user) loadPending();
    // Зөвхөн хэрэглэгч солигдоход.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.id]);

  const loading = !ready || (user && pending === undefined);

  return (
    <section id="tickets" className={`container ${t.page}`} aria-labelledby="tickets-title">
      <div className={s.head}>
        <span className={s.eyebrow}>{tr("Тасалбар", "Tickets")}</span>
        <h1 id="tickets-title" className={s.title}>
          {tr("Тасалбар захиалах", "Order tickets")}
        </h1>
        <p className={s.lead}>
          {tr(
            "Тасалбараа сонгоод захиална уу. Төлбөр баталгаажсаны дараа тасалбар тань идэвхжинэ.",
            "Choose your ticket and place an order. Your ticket becomes active once the payment is confirmed.",
          )}
        </p>
      </div>

      {error && <div className={`${s.card} ${s.soon}`}>{tr("Мэдээлэл ачаалж чадсангүй.", "Could not load the information.")}</div>}
      {data && types.length === 0 && <div className={`${s.card} ${s.soon}`}>{tr("Тасалбарын худалдаа тун удахгүй эхэлнэ.", "Ticket sales will start soon.")}</div>}

      {loading && types.length > 0 && <div className={`${s.card} ${s.soon}`}>{tr("Ачаалж байна...", "Loading...")}</div>}

      {!loading && pending ? (
        <OrderResult order={pending} onCancelled={() => setPending(null)} onSettled={loadPending} />
      ) : (
        !loading &&
        types.length > 0 && (
          <>
            <div className={t.grid} role="radiogroup" aria-label={tr("Тасалбарын төрөл", "Ticket type")}>
              {types.map((tt) => {
                const soldOut = tt.sold_out || !tt.is_on_sale;
                return (
                  <button
                    key={tt.id}
                    type="button"
                    role="radio"
                    aria-checked={selected?.id === tt.id}
                    disabled={soldOut}
                    className={`${t.ticket} ${selected?.id === tt.id ? t.active : ""}`}
                    onClick={() => setSelected(tt)}
                  >
                    <span className={t.name}>{tr(tt.name, tt.name_en)}</span>
                    <strong className={t.price}>{money(tt.price)}</strong>
                    {tt.people_per_ticket > 1 && <span className={t.desc}>{tr(`1 тасалбар — ${tt.people_per_ticket} хүн`, `1 ticket — ${tt.people_per_ticket} people`)}</span>}
                    {tt.description && <span className={t.desc}>{tr(tt.description, tt.description_en)}</span>}
                    {!tt.allows_promo && <span className={t.desc}>{tr("Промо код хамаарахгүй", "Promo codes not applicable")}</span>}
                    <span className={t.meta}>
                      {soldOut
                        ? tr("Дууссан", "Sold out")
                        : tr(`Худалдаа ${dateTime(tt.sales_end)} хүртэл`, `On sale until ${dateTime(tt.sales_end)}`)}
                    </span>
                  </button>
                );
              })}
            </div>
            {selected &&
              (user ? (
                <OrderForm key={selected.id} type={selected} onOrdered={setPending} onPendingExists={loadPending} />
              ) : (
                <LoginPrompt />
              ))}
          </>
        )
      )}
    </section>
  );
}

function LoginPrompt() {
  const { openAuth } = useAuth();
  const { t: tr } = useLang();
  return (
    <div className={`${s.card} ${t.form}`}>
      <strong className={t.formTitle}>{tr("Захиалахын тулд нэвтэрнэ үү", "Log in to order")}</strong>
      <p className={t.who}>
        {tr(
          "Тасалбарыг зөвхөн бүртгэлтэй хэрэглэгч захиална. Бүртгүүлэхдээ имэйл, утсаа нэг удаагийн кодоор баталгаажуулна. Тасалбар тань «Миний тасалбар» хэсэгт хадгалагдана.",
          "Only registered users can order tickets. When you sign up, you verify your email and phone with a one-time code. Your ticket is saved under “My tickets”.",
        )}
      </p>
      <div className={t.resultActions}>
        <button type="button" className="btn btn-primary" onClick={() => openAuth("login")}>
          {tr("Нэвтрэх", "Log in")}
        </button>
        <button type="button" className="btn btn-ghost" onClick={() => openAuth("register")}>
          {tr("Бүртгүүлэх", "Sign up")}
        </button>
      </div>
    </div>
  );
}

function OrderForm({
  type,
  onOrdered,
  onPendingExists,
}: {
  type: TicketType;
  onOrdered: (o: TicketOrder) => void;
  onPendingExists: () => void;
}) {
  const { user, authApi } = useAuth();
  const { lang, t: tr } = useLang();
  const max = Math.max(1, type.max_per_order);
  const [qty, setQty] = useState(1);
  const [errors, setErrors] = useState<ApiErrors>({});
  const [busy, setBusy] = useState(false);
  const [promoInput, setPromoInput] = useState("");
  const [promo, setPromo] = useState<PromoCheck | null>(null);
  const [promoError, setPromoError] = useState("");
  const [promoBusy, setPromoBusy] = useState(false);

  const subtotal = type.price * qty;
  const discount = promo ? promoDiscount(promo, type.price, qty) : 0;

  const applyPromo = async () => {
    const code = promoInput.trim();
    if (!code) return;
    setPromoBusy(true);
    setPromoError("");
    try {
      setPromo(await authApi<PromoCheck>("/tickets/promo/check/", {
        method: "POST",
        body: JSON.stringify({ code, ticket_type: type.id, quantity: qty }),
      }));
    } catch (err) {
      setPromo(null);
      setPromoError(
        err instanceof ApiError
          ? (errorText(err.errors.promo_code) ?? errorText(err.errors.detail) ?? errorText(err.errors.ticket_type) ?? "Алдаа гарлаа.")
          : "Алдаа гарлаа.",
      );
    } finally {
      setPromoBusy(false);
    }
  };

  const removePromo = () => {
    setPromo(null);
    setPromoInput("");
    setPromoError("");
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErrors({});
    try {
      const res = await authApi<TicketOrder>("/tickets/orders/", {
        method: "POST",
        body: JSON.stringify({ ticket_type: type.id, quantity: qty, promo_code: promo?.code ?? "" }),
      });
      onOrdered(res);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      if (err instanceof ApiError && err.errors.pending_code) {
        // Өөр таб/төхөөрөмжөөс захиалсан бол тэр захиалгыг харуулна.
        onPendingExists();
        return;
      }
      if (err instanceof ApiError && err.errors.promo_code) {
        // Захиалах хооронд код идэвхгүй болсон/дууссан — хөнгөлөлтийг арилгаж, шалтгааныг кодын талбарт харуулна.
        setPromo(null);
        setPromoError(errorText(err.errors.promo_code) ?? "");
        return;
      }
      setErrors(err instanceof ApiError ? err.errors : { detail: "Алдаа гарлаа." });
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className={`${s.card} ${t.form}`} onSubmit={submit} noValidate>
      <div className={t.row}>
        <div>
          <span className={s.eyebrow}>{tr("Сонгосон", "Selected")}</span>
          <strong className={t.formTitle}>{tr(type.name, type.name_en)}</strong>
        </div>
        <div className={t.qty} aria-label={tr("Тоо ширхэг", "Quantity")}>
          <button type="button" onClick={() => setQty((q) => Math.max(1, q - 1))} disabled={qty <= 1} aria-label={tr("Хасах", "Decrease")}>
            −
          </button>
          <span>{qty}</span>
          <button type="button" onClick={() => setQty((q) => Math.min(max, q + 1))} disabled={qty >= max} aria-label={tr("Нэмэх", "Increase")}>
            +
          </button>
        </div>
        <div className={t.total}>
          <span>{tr("Нийт", "Total")}</span>
          {discount > 0 && <s className={t.oldTotal}>{money(subtotal)}</s>}
          <strong>{money(subtotal - discount)}</strong>
        </div>
      </div>

      <div className={t.promo}>
        {!type.allows_promo ? (
          <p className={t.who}>{tr("Энэ тасалбарт промо код хэрэглэх боломжгүй.", "Promo codes can’t be used for this ticket.")}</p>
        ) : promo ? (
          <p className={t.promoApplied}>
            <span>
              {tr("Промо код", "Promo code")} <strong>{promo.code}</strong>
              {" · "}
              {promo.discount_type === "percent"
                ? `−${promo.discount_value}%`
                : tr(`Тасалбар бүрээс −${money(promo.discount_value)}`, `−${money(promo.discount_value)} per ticket`)}
              {" · "}
              {tr("хөнгөлөлт", "you save")} <strong>{money(discount)}</strong>
            </span>
            <button type="button" className={t.link} onClick={removePromo}>
              {tr("Хасах", "Remove")}
            </button>
          </p>
        ) : (
          <div className={`${fieldStyles.field} ${t.promoField}`} data-invalid={promoError ? "" : undefined}>
            <span>{tr("Промо код", "Promo code")}</span>
            <div className={t.promoRow}>
              <input
                value={promoInput}
                onChange={(e) => {
                  setPromoInput(e.target.value.toUpperCase());
                  setPromoError("");
                }}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    void applyPromo();
                  }
                }}
                maxLength={30}
                autoCapitalize="characters"
                autoComplete="off"
                spellCheck={false}
                aria-label={tr("Промо код", "Promo code")}
              />
              <button type="button" className="btn btn-ghost" onClick={applyPromo} disabled={!promoInput.trim() || promoBusy}>
                {promoBusy ? tr("Шалгаж байна...", "Checking...") : tr("Хэрэглэх", "Apply")}
              </button>
            </div>
            {promoError && <small className={fieldStyles.error} role="alert">{trMsg(lang, promoError)}</small>}
          </div>
        )}
      </div>

      <p className={t.who}>
        {type.people_per_ticket > 1 && (
          <>
            {tr(`${qty} тасалбар — нийт`, `${qty} ${qty === 1 ? "ticket admits" : "tickets admit"}`)}{" "}
            <strong>
              {qty * type.people_per_ticket} {tr("хүн", "people")}
            </strong>
            {tr(" нэвтэрнэ.", ".")}{" "}
          </>
        )}
        {tr("Тасалбарын QR", "Your ticket QR code will be sent to")} <strong>{user?.email}</strong>{" "}
        {tr("хаяг руу илгээгдэж, «Миний тасалбар» хэсэгт харагдана.", "and shown under “My tickets”.")}
      </p>

      <FormError>
        {errorText(errors.detail) ??
          errorText(errors.non_field_errors) ??
          errorText(errors.quantity) ??
          errorText(errors.ticket_type)}
      </FormError>
      <button type="submit" className={`btn btn-primary ${t.submit}`} disabled={busy}>
        {busy ? tr("Захиалж байна...", "Placing order...") : tr("Захиалах", "Place order")}
      </button>
    </form>
  );
}

function OrderResult({
  order,
  onCancelled,
  onSettled,
}: {
  order: TicketOrder;
  onCancelled: () => void;
  onSettled: () => void;
}) {
  const { authApi } = useAuth();
  const { lang, t: tr } = useLang();
  const [ask, confirmDialog] = useConfirm();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const p = order.payment;
  const [method, setMethod] = useState<PaymentMethod>("qpay");
  const byBank = !p.qpay || method === "bank";

  const cancel = async () => {
    if (!(await ask({
      title: tr("Захиалга цуцлах уу?", "Cancel this order?"),
      message: tr(`${order.payment_code} захиалга цуцлагдана.`, `Order ${order.payment_code} will be cancelled.`),
      confirmLabel: tr("Цуцлах", "Cancel order"),
      cancelLabel: tr("Болих", "Keep it"),
    }))) return;
    setBusy(true);
    setError("");
    try {
      await authApi(`/tickets/my/${order.payment_code}/cancel/`, { method: "POST" });
      onCancelled();
    } catch (e) {
      setError(e instanceof ApiError ? (errorText(e.errors.detail) ?? "Алдаа гарлаа.") : "Алдаа гарлаа.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className={`${s.card} ${t.result}`}>
      {confirmDialog}
      <div>
        <span className={s.eyebrow}>{tr("Төлбөр хүлээгдэж байна", "Awaiting payment")}</span>
        <h3 className={t.formTitle}>
          {tr(order.ticket_type_name, order.ticket_type_name_en)} × {order.quantity}
        </h3>
      </div>

      {p.qpay && (
        <>
          <PaymentMethodPicker value={method} onChange={setMethod} />
          {/* Арга солиход ч төлөв шалгалт үргэлжлэхийн тулд устгахгүй, зөвхөн нууна. */}
          <div hidden={byBank}>
            <QPayPanel order={order} onSettled={onSettled} />
          </div>
        </>
      )}

      {byBank && (
        <div className={t.payBox}>
          <dl className={t.payGrid}>
            <div>
              <dt>{tr("Шилжүүлэх данс", "Bank account")}</dt>
              <dd>
                {p.account_number ? <CopyCode code={p.account_number} large /> : tr("Тун удахгүй", "Coming soon")}
                <small>{trMsg(lang, p.bank)}</small>
              </dd>
            </div>
            <div>
              <dt>{tr("Дансны нэр", "Account holder")}</dt>
              <dd>{p.account_holder || "—"}</dd>
            </div>
            <div>
              <dt>{tr("Нийт дүн", "Total amount")}</dt>
              <dd className={t.amount}>{money(order.amount_due)}</dd>
              {order.discount_amount > 0 && (
                <small>
                  {tr(
                    `${order.promo_code} кодоор ${money(order.discount_amount)} хөнгөлсөн`,
                    `${money(order.discount_amount)} off with ${order.promo_code}`,
                  )}
                </small>
              )}
            </div>
            <div>
              <dt>{tr("Гүйлгээний утга", "Transfer description")}</dt>
              <dd>
                <CopyCode code={order.payment_code} large />
                <small>{tr("Зөвхөн энэ 6 оронтой кодыг бичнэ үү", "Write only this 6-character code")}</small>
              </dd>
            </div>
          </dl>
          {p.iban && <p className={t.iban}>{tr("Бусад банкнаас", "From other banks")}: IBAN <CopyCode code={p.iban} small /></p>}
        </div>
      )}

      <div className={t.notice} role="status">
        <strong>
          {tr(`${dateTime(order.expires_at)}-с өмнө төлнө үү.`, `Please pay before ${dateTime(order.expires_at)}.`)}
        </strong>
        <span>
          {tr(
            `Энэ хугацаанд төлбөр орохгүй бол захиалга автоматаар цуцлагдана. Төлбөр ${byBank ? "2–3 цагийн дотор " : ""}баталгаажмагц тасалбарын QR`,
            `If we don't receive the payment by then, the order is cancelled automatically. Once your payment is confirmed${byBank ? " (within 2–3 hours)" : ""}, the ticket QR code is sent to`,
          )}{" "}
          <b>{order.email}</b>{" "}
          {tr(
            `хаяг руу илгээгдэж, «Миний тасалбар» хэсэгт харагдана. Нэг QR ${order.people} хүнд хүчинтэй.`,
            `and shown under “My tickets”. The QR code is valid for ${order.people} ${order.people === 1 ? "person" : "people"}.`,
          )}
        </span>
      </div>

      {error && <FormError>{error}</FormError>}
      <div className={t.resultActions}>
        <Link href="/tickets/my" className="btn btn-primary">
          {tr("Миний тасалбар", "My tickets")}
        </Link>
        {order.can_cancel && (
          <button type="button" className="btn btn-ghost" onClick={cancel} disabled={busy}>
            {tr("Захиалга цуцлах", "Cancel order")}
          </button>
        )}
      </div>
    </div>
  );
}
