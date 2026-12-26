"use client";

import type { PaymentMethod } from "@/lib/api";
import { useLang } from "@/lib/lang";
import t from "./PaymentMethodPicker.module.css";

/** Төлбөрийн хэрэгсэл сонгох: QPay эсвэл дансаар шилжүүлэх. Дансаар зөвхөн нэвтэрсэн хэрэглэгч төлнө. */
export default function PaymentMethodPicker({
  value,
  onChange,
  qpayAvailable,
  bankAvailable,
}: {
  value: PaymentMethod;
  onChange: (method: PaymentMethod) => void;
  qpayAvailable: boolean;
  bankAvailable: boolean;
}) {
  const { t: tr } = useLang();
  const options: { method: PaymentMethod; label: string; hint: string; available: boolean }[] = [
    {
      method: "qpay",
      label: "QPay",
      hint: qpayAvailable
        ? tr("Аль ч банкны аппаар. Шууд баталгаажна", "With any banking app. Confirmed right away")
        : tr("Одоогоор боломжгүй", "Currently unavailable"),
      available: qpayAvailable,
    },
    {
      method: "bank",
      label: tr("Дансаар шилжүүлэх", "Bank transfer"),
      hint: bankAvailable
        ? tr("2–3 цагийн дотор баталгаажна", "Confirmed within 2–3 hours")
        : tr("Зөвхөн нэвтэрсэн хэрэглэгч", "Only for logged-in users"),
      available: bankAvailable,
    },
  ];

  return (
    <fieldset className={t.picker}>
      <legend className={t.legend}>{tr("Төлбөрийн хэрэгсэл", "Payment method")}</legend>
      {options.map((o) => (
        <label key={o.method} className={t.option}>
          <input
            type="radio"
            name="payment-method"
            value={o.method}
            checked={value === o.method}
            disabled={!o.available}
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
