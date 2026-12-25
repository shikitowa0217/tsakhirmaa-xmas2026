"use client";

import { useLang } from "@/lib/lang";
import t from "./PaymentMethodPicker.module.css";

export type PaymentMethod = "qpay" | "bank";

/** Төлбөрийн арга сонгох: QPay эсвэл дансаар шилжүүлэх. */
export default function PaymentMethodPicker({
  value,
  onChange,
}: {
  value: PaymentMethod;
  onChange: (method: PaymentMethod) => void;
}) {
  const { t: tr } = useLang();
  const options: { method: PaymentMethod; label: string; hint: string }[] = [
    { method: "qpay", label: tr("QPay-ээр төлөх", "Pay with QPay"), hint: tr("Шууд баталгаажна", "Confirmed right away") },
    {
      method: "bank",
      label: tr("Дансаар шилжүүлэх", "Bank transfer"),
      hint: tr("2–3 цагийн дотор баталгаажна", "Confirmed within 2–3 hours"),
    },
  ];

  return (
    <fieldset className={t.picker}>
      <legend>{tr("Төлбөрийн арга", "Payment method")}</legend>
      {options.map((o) => (
        <label key={o.method} className={t.option}>
          <input
            type="radio"
            name="payment-method"
            value={o.method}
            checked={value === o.method}
            onChange={() => onChange(o.method)}
          />
          <span>
            <strong>{o.label}</strong>
            <small>{o.hint}</small>
          </span>
        </label>
      ))}
    </fieldset>
  );
}
