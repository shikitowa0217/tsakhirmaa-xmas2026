"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ApiError, errorText, type ApiErrors, type TicketOrder, type TicketType } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateTime, money } from "@/lib/format";
import { useEvent } from "@/lib/useEvent";
import s from "../landing/Section.module.css";
import CopyCode from "../ui/CopyCode";
import { FormError } from "../ui/Field";
import t from "./TicketOrder.module.css";
import { useConfirm } from "@/components/ui/useConfirm";

/** Тасалбар захиалах хуудас (/tickets). Зөвхөн нэвтэрсэн хэрэглэгч, нэг хүнд нэг төлөгдөөгүй захиалга. */
export default function TicketOrderPage() {
  const { data, error } = useEvent();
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
        <span className={s.eyebrow}>Тасалбар</span>
        <h1 id="tickets-title" className={s.title}>
          Тасалбар захиалах
        </h1>
        <p className={s.lead}>Тасалбараа сонгоод захиална уу. Төлбөр баталгаажсаны дараа тасалбар тань идэвхжинэ.</p>
      </div>

      {error && <div className={`${s.card} ${s.soon}`}>Мэдээлэл ачаалж чадсангүй.</div>}
      {data && types.length === 0 && <div className={`${s.card} ${s.soon}`}>Тасалбарын худалдаа тун удахгүй эхэлнэ.</div>}

      {loading && types.length > 0 && <div className={`${s.card} ${s.soon}`}>Ачаалж байна...</div>}

      {!loading && pending ? (
        <OrderResult order={pending} onCancelled={() => setPending(null)} />
      ) : (
        !loading &&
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
                    {tt.people_per_ticket > 1 && <span className={t.desc}>1 тасалбар — {tt.people_per_ticket} хүн</span>}
                    {tt.description && <span className={t.desc}>{tt.description}</span>}
                    <span className={t.meta}>
                      {soldOut ? "Дууссан" : `Худалдаа ${dateTime(tt.sales_end)} хүртэл`}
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
  return (
    <div className={`${s.card} ${t.form}`}>
      <strong className={t.formTitle}>Захиалахын тулд нэвтэрнэ үү</strong>
      <p className={t.who}>
        Тасалбарыг зөвхөн бүртгэлтэй хэрэглэгч захиална. Бүртгүүлэхдээ имэйл, утсаа нэг удаагийн кодоор баталгаажуулна.
        Тасалбар тань «Миний тасалбар» хэсэгт хадгалагдана.
      </p>
      <div className={t.resultActions}>
        <button type="button" className="btn btn-primary" onClick={() => openAuth("login")}>
          Нэвтрэх
        </button>
        <button type="button" className="btn btn-ghost" onClick={() => openAuth("register")}>
          Бүртгүүлэх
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
  const max = Math.max(1, type.max_per_order);
  const [qty, setQty] = useState(1);
  const [errors, setErrors] = useState<ApiErrors>({});
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErrors({});
    try {
      const res = await authApi<TicketOrder>("/tickets/orders/", {
        method: "POST",
        body: JSON.stringify({ ticket_type: type.id, quantity: qty }),
      });
      onOrdered(res);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      if (err instanceof ApiError && err.errors.pending_code) {
        // Өөр таб/төхөөрөмжөөс захиалсан бол тэр захиалгыг харуулна.
        onPendingExists();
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

      <p className={t.who}>
        {type.people_per_ticket > 1 && (
          <>
            {qty} тасалбар — нийт <strong>{qty * type.people_per_ticket} хүн</strong> нэвтэрнэ.{" "}
          </>
        )}
        Тасалбарын QR <strong>{user?.email}</strong> хаяг руу илгээгдэж, «Миний тасалбар» хэсэгт харагдана.
      </p>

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

function OrderResult({ order, onCancelled }: { order: TicketOrder; onCancelled: () => void }) {
  const { authApi } = useAuth();
  const [ask, confirmDialog] = useConfirm();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const p = order.payment;

  const cancel = async () => {
    if (!(await ask({ title: "Захиалга цуцлах уу?", message: `${order.payment_code} захиалга цуцлагдана.`, confirmLabel: "Цуцлах" }))) return;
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
        <span className={s.eyebrow}>Төлбөр хүлээгдэж байна</span>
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
        <strong>{dateTime(order.expires_at)}-с өмнө шилжүүлнэ үү.</strong>
        <span>
          Энэ хугацаанд төлбөр орохгүй бол захиалга автоматаар цуцлагдана. Төлбөр 2–3 цагийн дотор баталгаажмагц
          тасалбарын QR <b>{order.email}</b> хаяг руу илгээгдэж, «Миний тасалбар» хэсэгт харагдана. Нэг QR {order.people}{" "}
          хүнд хүчинтэй.
        </span>
      </div>

      {error && <FormError>{error}</FormError>}
      <div className={t.resultActions}>
        <Link href="/tickets/my" className="btn btn-primary">
          Миний тасалбар
        </Link>
        {order.can_cancel && (
          <button type="button" className="btn btn-ghost" onClick={cancel} disabled={busy}>
            Захиалга цуцлах
          </button>
        )}
      </div>
    </div>
  );
}
