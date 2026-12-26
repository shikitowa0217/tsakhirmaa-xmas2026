"use client";

import type { ReactNode } from "react";
import type { PaymentMethod } from "@/lib/api";
import { img } from "@/lib/event";
import { useLang } from "@/lib/lang";
import t from "./PaymentMethodPicker.module.css";

/** Төлбөрийн хэрэгсэл сонгох: QPay эсвэл дансаар шилжүүлэх (зөвхөн нэвтэрсэн хэрэглэгч). Утсан дээр icon хэлбэрээр харагдана. */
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
  const options: { method: PaymentMethod; icon: ReactNode; label: string; hint: string; available: boolean }[] = [
    {
      method: "qpay",
      // eslint-disable-next-line @next/next/no-img-element
      icon: <img src={img("qpay-icon.webp")} alt="" width={52} height={52} />,
      label: "QPay",
      hint: qpayAvailable
        ? tr("Аль ч банкны аппаар. Шууд баталгаажна", "With any banking app. Confirmed right away")
        : tr("Одоогоор боломжгүй", "Currently unavailable"),
      available: qpayAvailable,
    },
    {
      method: "bank",
      icon: <BankIcon />,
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
          <span className={t.icon} aria-hidden="true">
            {o.icon}
          </span>
          <span className={t.text}>
            <strong>{o.label}</strong>
            <small>{o.hint}</small>
          </span>
        </label>
      ))}
    </fieldset>
  );
}

function BankIcon() {
  return (
    <svg viewBox="0 0 24 24" width={40} height={40} fill="none" stroke="currentColor" strokeWidth={1.7} strokeLinecap="round" strokeLinejoin="round">
      <path d="M3 9.5 12 4l9 5.5H3ZM5.5 9.5V17M10 9.5V17M14 9.5V17M18.5 9.5V17M3.5 20h17M4.5 17h15" />
    </svg>
  );
}
