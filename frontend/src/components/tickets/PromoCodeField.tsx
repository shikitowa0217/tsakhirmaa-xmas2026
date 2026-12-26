"use client";

import { useState, type FormEvent } from "react";
import { ApiError, errorText, type TicketOrder } from "@/lib/api";
import { useLang } from "@/lib/lang";
import { trMsg } from "@/lib/messages";
import type { OpenOrder, OrderActions } from "@/lib/ticketOrders";
import { fieldStyles } from "../ui/Field";
import t from "./PromoCodeField.module.css";

const messageOf = (e: unknown) =>
  (e instanceof ApiError && (errorText(e.errors.promo_code) ?? errorText(e.errors.detail))) || "Алдаа гарлаа.";

/** Захиалгад промо код хэрэглэх, хасах. Дансаар шилжүүлэх дүн тогтсоны дараа зөвхөн харуулна. */
export default function PromoCodeField({
  order,
  applyPromo,
  onChange,
}: {
  order: OpenOrder;
  applyPromo: OrderActions["applyPromo"];
  onChange: (order: TicketOrder) => void;
}) {
  const { lang, t: tr } = useLang();
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const locked = order.payment_method === "bank";

  const send = async (promoCode: string) => {
    setBusy(true);
    setError("");
    try {
      onChange(await applyPromo(promoCode));
      setCode("");
    } catch (e) {
      setError(messageOf(e));
    } finally {
      setBusy(false);
    }
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (code.trim()) void send(code.trim());
  };

  if (order.promo_code) {
    return (
      <p className={t.applied}>
        <span>
          {tr("Промо код", "Promo code")} <strong>{order.promo_code}</strong>
        </span>
        {!locked && (
          <button type="button" className={t.remove} onClick={() => send("")} disabled={busy}>
            {tr("Хасах", "Remove")}
          </button>
        )}
      </p>
    );
  }
  if (!order.allows_promo) {
    return <p className={t.note}>{tr("Энэ тасалбарт промо код хэрэглэх боломжгүй.", "Promo codes can’t be used for this ticket.")}</p>;
  }
  if (locked) return null;

  return (
    <form className={fieldStyles.field} data-invalid={error ? "" : undefined} onSubmit={submit}>
      <span>{tr("Промо код", "Promo code")}</span>
      <div className={t.row}>
        <input
          value={code}
          onChange={(e) => {
            setCode(e.target.value.toUpperCase());
            setError("");
          }}
          placeholder={tr("Промо код", "Promo code")}
          maxLength={30}
          autoCapitalize="characters"
          autoComplete="off"
          spellCheck={false}
          aria-label={tr("Промо код", "Promo code")}
        />
        <button type="submit" className={`btn btn-ghost ${t.apply}`} disabled={!code.trim() || busy}>
          {tr("Оруулах", "Apply")}
        </button>
      </div>
      {error && (
        <small className={fieldStyles.error} role="alert">
          {trMsg(lang, error)}
        </small>
      )}
    </form>
  );
}
