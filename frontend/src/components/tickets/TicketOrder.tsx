"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { api, ApiError, errorText, type ApiErrors, type TicketOrder, type TicketType } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateTime, money } from "@/lib/format";
import { useEvent } from "@/lib/useEvent";
import s from "../landing/Section.module.css";
import CopyCode from "../ui/CopyCode";
import Field, { FormError } from "../ui/Field";
import t from "./TicketOrder.module.css";

/** Тасалбар захиалах хуудас (/tickets). */
export default function TicketOrderPage() {
  const { data, error } = useEvent();
  const types = data?.ticket_types ?? [];
  const [selected, setSelected] = useState<TicketType | null>(null);
  const [order, setOrder] = useState<TicketOrder | null>(null);

  return (
    <section id="tickets" className={`container ${t.page}`} aria-labelledby="tickets-title">
      <div className={s.head}>
        <span className={s.eyebrow}>Тасалбар</span>
        <h1 id="tickets-title" className={s.title}>
          Тасалбар захиалах
        </h1>
        <p className={s.lead}>Тасалбараа сонгоод захиална уу. Төлбөр баталгаажсаны дараа тасалбар тань идэвхжинэ.</p>
      </div>

      {error && <div className={`${s.card} ${s.soon}`}>Мэдээлэл ачаалж чадсангүй.</div>}
      {data && types.length === 0 && <div className={`${s.card} ${s.soon}`}>Тасалбарын худалдаа тун удахгүй эхэлнэ.</div>}

      {order ? (
        <OrderResult order={order} onNew={() => setOrder(null)} />
      ) : (
        types.length > 0 && (
          <>
            <div className={t.grid} role="radiogroup" aria-label="Тасалбарын төрөл">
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
                    <span className={t.name}>{tt.name}</span>
                    <strong className={t.price}>{money(tt.price)}</strong>
                    {tt.description && <span className={t.desc}>{tt.description}</span>}
                    <span className={t.meta}>
                      {soldOut ? "Дууссан" : `Худалдаа ${dateTime(tt.sales_end)} хүртэл`}
                    </span>
                  </button>
                );
              })}
            </div>
            {selected && <OrderForm key={selected.id} type={selected} onOrdered={setOrder} />}
          </>
        )
      )}
    </section>
  );
}

function OrderForm({ type, onOrdered }: { type: TicketType; onOrdered: (o: TicketOrder) => void }) {
  const { user, authApi, openAuth } = useAuth();
  const max = Math.max(1, type.max_per_order);
  const [qty, setQty] = useState(1);
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [errors, setErrors] = useState<ApiErrors>({});
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErrors({});
    const body = JSON.stringify(user ? { ticket_type: type.id, quantity: qty } : { ticket_type: type.id, quantity: qty, phone, email });
    try {
      const res = user
        ? await authApi<TicketOrder>("/tickets/orders/", { method: "POST", body })
        : await api<TicketOrder>("/tickets/orders/", { method: "POST", body });
      onOrdered(res);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      setErrors(err instanceof ApiError ? err.errors : { detail: "Алдаа гарлаа." });
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className={`${s.card} ${t.form}`} onSubmit={submit} noValidate>
      <div className={t.row}>
        <div>
          <span className={s.eyebrow}>Сонгосон</span>
          <strong className={t.formTitle}>{type.name}</strong>
        </div>
        <div className={t.qty} aria-label="Тоо ширхэг">
          <button type="button" onClick={() => setQty((q) => Math.max(1, q - 1))} disabled={qty <= 1} aria-label="Хасах">
            −
          </button>
          <span>{qty}</span>
          <button type="button" onClick={() => setQty((q) => Math.min(max, q + 1))} disabled={qty >= max} aria-label="Нэмэх">
            +
          </button>
        </div>
        <div className={t.total}>
          <span>Нийт</span>
          <strong>{money(type.price * qty)}</strong>
        </div>
      </div>

      {user ? (
        <p className={t.who}>
          Захиалга таны бүртгэлд холбогдоно: {user.email} · {user.phone}
        </p>
      ) : (
        <>
          <div className={t.fields}>
            <Field label="Утасны дугаар" error={errorText(errors.phone)}>
              <input type="tel" inputMode="numeric" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="99112233" autoComplete="tel" />
            </Field>
            <Field label="Имэйл" error={errorText(errors.email)}>
              <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" />
            </Field>
          </div>
          <p className={t.who}>
            Бүртгэлтэй бол{" "}
            <button type="button" className={t.link} onClick={() => openAuth("login")}>
              нэвтэрч
            </button>{" "}
            захиалгаа бүртгэлдээ хадгалаарай.
          </p>
        </>
      )}

      <FormError>
        {errorText(errors.detail) ??
          errorText(errors.non_field_errors) ??
          errorText(errors.quantity) ??
          errorText(errors.ticket_type)}
      </FormError>
      <button type="submit" className={`btn btn-primary ${t.submit}`} disabled={busy}>
        {busy ? "Захиалж байна..." : "Захиалах"}
      </button>
    </form>
  );
}

function OrderResult({ order, onNew }: { order: TicketOrder; onNew: () => void }) {
  const { user } = useAuth();
  const p = order.payment;
  return (
    <div className={`${s.card} ${t.result}`}>
      <div>
        <span className={s.eyebrow}>Захиалга үүслээ</span>
        <h3 className={t.formTitle}>
          {order.ticket_type_name} × {order.quantity}
        </h3>
      </div>

      <div className={t.payBox}>
        <dl className={t.payGrid}>
          <div>
            <dt>Шилжүүлэх данс</dt>
            <dd>
              {p.account_number ? <CopyCode code={p.account_number} large /> : "Тун удахгүй"}
              <small>{p.bank}</small>
            </dd>
          </div>
          <div>
            <dt>Дансны нэр</dt>
            <dd>{p.account_holder || "—"}</dd>
          </div>
          <div>
            <dt>Нийт дүн</dt>
            <dd className={t.amount}>{money(order.amount_due)}</dd>
          </div>
          <div>
            <dt>Гүйлгээний утга</dt>
            <dd>
              <CopyCode code={order.payment_code} large />
              <small>Зөвхөн энэ 6 оронтой кодыг бичнэ үү</small>
            </dd>
          </div>
        </dl>
        {p.iban && <p className={t.iban}>Бусад банкнаас: IBAN <CopyCode code={p.iban} small /></p>}
      </div>

      <div className={t.notice} role="status">
        <strong>Таны төлбөр 2–3 цагийн дотор баталгаажна.</strong>
        <span>
          Баталгаажмагц тасалбарын QR код <b>{order.email}</b> хаяг руу илгээгдэнэ
          {user ? " бөгөөд «Миний тасалбар» хэсэгт харагдана" : ""}. Нэг QR {order.quantity} хүнд хүчинтэй.
        </span>
      </div>

      <div className={t.resultActions}>
        {user && (
          <Link href="/tickets/my" className="btn btn-primary">
            Миний тасалбар
          </Link>
        )}
        <button type="button" className="btn btn-ghost" onClick={onNew}>
          Өөр тасалбар захиалах
        </button>
      </div>
    </div>
  );
}
