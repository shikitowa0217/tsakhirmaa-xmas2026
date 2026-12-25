"use client";

import { useLang } from "@/lib/lang";
import s from "./PaymentMethodPicker.module.css";

export type PaymentMethod = "qpay" | "bank";

/** Төлбөрийн арга сонгох: QPay эсвэл дансаар шилжүүлэх. */
export default function PaymentMethodPicker({
  value,
  onChange,
}: {
  value: PaymentMethod;
  onChange: (method: PaymentMethod) => void;
}) {
  const { t } = useLang();
  const options: { method: PaymentMethod; label: string; hint: string }[] = [
    { method: "qpay", label: t("QPay-ээр төлөх", "Pay with QPay"), hint: t("Шууд баталгаажна", "Confirmed right away") },
    {
      method: "bank",
      label: t("Дансаар шилжүүлэх", "Bank transfer"),
      hint: t("Зохион байгуулагч шалгаж баталгаажуулна", "Checked and confirmed by the organizer"),
    },
  ];

  return (
    <fieldset className={s.picker}>
      <legend>{t("Төлбөрийн арга", "Payment method")}</legend>
      {options.map((o) => (
        <label key={o.method} className={s.option}>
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
