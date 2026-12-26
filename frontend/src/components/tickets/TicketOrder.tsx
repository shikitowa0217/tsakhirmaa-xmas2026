"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState, type ChangeEvent, type FormEvent } from "react";
import {
  api, ApiError, errorText, promoDiscount,
  type ApiErrors, type NewGuestOrder, type PromoCheck, type QPayInvoice, type TicketOrder, type TicketType,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateTime, money } from "@/lib/format";
import { useGuestOrder } from "@/lib/guestOrder";
import { useLang } from "@/lib/lang";
import { trMsg } from "@/lib/messages";
import { useEvent } from "@/lib/useEvent";
import s from "../landing/Section.module.css";
import CopyCode from "../ui/CopyCode";
import Field, { FormError, fieldStyles } from "../ui/Field";
import GuestOrder from "./GuestOrder";
import PaymentMethodPicker, { type PaymentMethod } from "./PaymentMethodPicker";
import QPayPanel from "./QPayPanel";
import t from "./TicketOrder.module.css";
import { useCancelOrder } from "./useCancelOrder";

const canBuy = (type: TicketType) => type.is_on_sale && !type.sold_out;

/** Худалдаанд ганцхан тасалбар байвал түүнийг, үгүй бол null. */
function onlyBuyable(types: TicketType[]): TicketType | null {
  const buyable = types.filter(canBuy);
  return buyable.length === 1 ? buyable[0] : null;
}

/**
 * Тасалбар захиалах хуудас (/tickets).
 * Нэвтэрсэн бол: QPay эсвэл дансаар төлнө, нэг хүнд нэг төлөгдөөгүй захиалга, тасалбар «Миний тасалбар»-т.
 * Нэвтрээгүй бол: нэр, утас, имэйл → QPay → QR тасалбар энэ хуудсанд ба имэйлээр (GuestOrder).
 */
export default function TicketOrderPage() {
  const { data, error } = useEvent();
  const { t: tr } = useLang();
  const { user, ready, authApi } = useAuth();
  const types = data?.ticket_types ?? [];
  const [selected, setSelected] = useState<TicketType | null>(null);
  // Сонголт хийх зүйлгүй бол шууд сонгоно. State-д хадгалснаар LiveUpdates өгөгдөл шинэчлэхэд бөглөж буй форм алга болохгүй.
  const defaultType = selected ? null : onlyBuyable(types);
  if (defaultType) setSelected(defaultType);
  // undefined — ачаалж байна, null — төлөгдөөгүй захиалга алга.
  const [pending, setPending] = useState<TicketOrder | null | undefined>(undefined);
  const guest = useGuestOrder();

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

  const loading = !ready || (user ? pending === undefined : guest.state.status === "loading");
  const guestOrder = !loading && !user && guest.state.status === "found" ? guest.state : null;
  const guestFailed = !loading && !user && guest.state.status === "failed";
  const choosing = !loading && !(user && pending) && !guestOrder && !guestFailed;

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
      {data && types.length === 0 && choosing && <div className={`${s.card} ${s.soon}`}>{tr("Тасалбарын худалдаа тун удахгүй эхэлнэ.", "Ticket sales will start soon.")}</div>}

      {loading && types.length > 0 && <div className={`${s.card} ${s.soon}`}>{tr("Ачаалж байна...", "Loading...")}</div>}

      {!loading && user && pending && (
        <OrderResult order={pending} onCancelled={() => setPending(null)} onSettled={loadPending} />
      )}
      {guestOrder && (
        <GuestOrder order={guestOrder.order} token={guestOrder.token} onChanged={guest.update} onLeave={guest.clear} />
      )}
      {guestFailed && (
        <div className={`${s.card} ${t.result}`}>
          <FormError>{tr("Таны захиалгын мэдээллийг ачаалж чадсангүй.", "Could not load your order.")}</FormError>
          <div className={t.resultActions}>
            <button type="button" className="btn btn-primary" onClick={guest.reload}>
              {tr("Дахин оролдох", "Try again")}
            </button>
          </div>
        </div>
      )}
      {choosing && types.length > 0 && (
        <>
          <div className={t.grid} role="radiogroup" aria-label={tr("Тасалбарын төрөл", "Ticket type")}>
            {types.map((tt) => {
              const soldOut = !canBuy(tt);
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
            (user || data?.payment.qpay ? (
              <OrderForm
                key={selected.id}
                type={selected}
                onOrdered={setPending}
                onGuestOrdered={guest.start}
                onPendingExists={loadPending}
              />
            ) : (
              <LoginPrompt />
            ))}
        </>
      )}
    </section>
  );
}

/** QPay идэвхгүй үед нэвтрэхгүйгээр захиалах боломжгүй. */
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

type Contact = { full_name: string; phone: string; email: string };

/** Нэвтрэхгүйгээр захиалах хүний мэдээлэл. */
function ContactFields({
  value,
  onChange,
  errors,
}: {
  value: Contact;
  onChange: (contact: Contact) => void;
  errors: ApiErrors;
}) {
  const { openAuth } = useAuth();
  const { t: tr } = useLang();
  const set = (key: keyof Contact) => (e: ChangeEvent<HTMLInputElement>) => onChange({ ...value, [key]: e.target.value });

  return (
    <>
      <div className={t.contact}>
        <Field label={tr("Нэр", "Name")} error={errorText(errors.full_name)}>
          <input value={value.full_name} onChange={set("full_name")} autoComplete="name" maxLength={150} />
        </Field>
        <Field label={tr("Утасны дугаар", "Phone number")} error={errorText(errors.phone)}>
          <input type="tel" inputMode="numeric" value={value.phone} onChange={set("phone")} placeholder="99112233" autoComplete="tel" />
        </Field>
        <Field label={tr("Имэйл (тасалбар очно)", "Email (for your ticket)")} error={errorText(errors.email)}>
          <input type="email" value={value.email} onChange={set("email")} autoComplete="email" />
        </Field>
      </div>
      <p className={t.who}>
        {tr("Бүртгэлтэй юу?", "Have an account?")}{" "}
        <button type="button" className={t.link} onClick={() => openAuth("login")}>
          {tr("Нэвтрэх", "Log in")}
        </button>{" "}
        {tr("— тасалбар тань «Миний тасалбар» хэсэгт хадгалагдана.", "to keep your ticket under “My tickets”.")}
      </p>
    </>
  );
}

function OrderForm({
  type,
  onOrdered,
  onGuestOrdered,
  onPendingExists,
}: {
  type: TicketType;
  onOrdered: (o: TicketOrder) => void;
  onGuestOrdered: (o: NewGuestOrder) => void;
  onPendingExists: () => void;
}) {
  const { user, authApi } = useAuth();
  const { lang, t: tr } = useLang();
  const max = Math.max(1, type.max_per_order);
  const [qty, setQty] = useState(1);
  const [contact, setContact] = useState<Contact>({ full_name: "", phone: "", email: "" });
  const [errors, setErrors] = useState<ApiErrors>({});
  const [busy, setBusy] = useState(false);
  const [promoInput, setPromoInput] = useState("");
  const [promo, setPromo] = useState<PromoCheck | null>(null);
  const [promoError, setPromoError] = useState("");
  const [promoBusy, setPromoBusy] = useState(false);

  const subtotal = type.price * qty;
  const discount = promo ? promoDiscount(promo, type.price, qty) : 0;
  const total = subtotal - discount;

  const applyPromo = async () => {
    const code = promoInput.trim();
    if (!code) return;
    setPromoBusy(true);
    setPromoError("");
    try {
      const send = user ? authApi : api;
      setPromo(await send<PromoCheck>("/tickets/promo/check/", {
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

  const placeOrder = async () => {
    const order = { ticket_type: type.id, quantity: qty, promo_code: promo?.code ?? "" };
    if (user) {
      onOrdered(await authApi<TicketOrder>("/tickets/orders/", { method: "POST", body: JSON.stringify(order) }));
    } else {
      const body = JSON.stringify({ ...order, ...contact });
      onGuestOrdered(await api<NewGuestOrder>("/tickets/guest/orders/", { method: "POST", body }));
    }
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErrors({});
    try {
      await placeOrder();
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
          <strong>{money(total)}</strong>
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
        {user ? (
          <>
            {tr("Тасалбарын QR", "Your ticket QR code will be sent to")} <strong>{user.email}</strong>{" "}
            {tr("хаяг руу илгээгдэж, «Миний тасалбар» хэсэгт харагдана.", "and shown under “My tickets”.")}
          </>
        ) : (
          tr(
            "Төлмөгц QR тасалбар тань дэлгэц дээр шууд гарч, имэйлээр мөн очно.",
            "As soon as you pay, your QR ticket appears on the screen and is also sent to your email.",
          )
        )}
      </p>

      {!user && <ContactFields value={contact} onChange={setContact} errors={errors} />}

      <FormError>
        {errorText(errors.detail) ??
          errorText(errors.non_field_errors) ??
          errorText(errors.quantity) ??
          errorText(errors.ticket_type)}
      </FormError>
      <button type="submit" className={`btn btn-primary ${t.submit}`} disabled={busy}>
        {busy
          ? tr("Захиалж байна...", "Placing order...")
          : user || total === 0
            ? tr("Захиалах", "Place order")
            : tr("QPay-ээр төлөх", "Pay with QPay")}
      </button>
      {!user && (
        <p className={t.who}>
          {tr("Захиалснаар та", "By ordering, you agree to the")}{" "}
          <Link href="/terms" target="_blank">
            {tr("Үйлчилгээний нөхцөл", "Terms of service")}
          </Link>{" "}
          {tr("болон", "and the")}{" "}
          <Link href="/privacy" target="_blank">
            {tr("Нууцлалын бодлого", "Privacy policy")}
          </Link>
          {tr("-г зөвшөөрнө.", ".")}
        </p>
      )}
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
  const router = useRouter();
  const code = order.payment_code;
  const { cancel, busy, error, dialog } = useCancelOrder({
    code,
    request: () => authApi(`/tickets/my/${code}/cancel/`, { method: "POST" }),
    onCancelled,
  });
  const p = order.payment;
  const [method, setMethod] = useState<PaymentMethod>("qpay");
  const byBank = !p.qpay || method === "bank";

  const openInvoice = useCallback(
    () => authApi<QPayInvoice>(`/payments/qpay/orders/${code}/`, { method: "POST" }),
    [authApi, code],
  );
  const loadOrder = useCallback(
    async () => (await authApi<TicketOrder[]>("/tickets/my/")).find((o) => o.payment_code === code),
    [authApi, code],
  );
  const leaveSettled = useCallback(
    (settled: TicketOrder | undefined) => {
      if (settled?.status === "paid") router.push("/tickets/my");
      else onSettled();
    },
    [router, onSettled],
  );

  return (
    <div className={`${s.card} ${t.result}`}>
      {dialog}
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
            <QPayPanel order={order} openInvoice={openInvoice} loadOrder={loadOrder} onSettled={leaveSettled} />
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
