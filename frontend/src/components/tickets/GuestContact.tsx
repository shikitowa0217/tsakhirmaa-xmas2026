"use client";

import type { ChangeEvent } from "react";
import { errorText, type ApiErrors } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useLang } from "@/lib/lang";
import type { Contact } from "@/lib/ticketOrders";
import Field from "../ui/Field";
import t from "./Checkout.module.css";

const PHONE_DIGITS = /^(976)?\d{8}$/;
const EMAIL = /^\S+@\S+\.\S+$/;

/** Илт алдааг сервер лүү илгээлгүй шууд харуулна. Эцсийн шалгалтыг backend хийнэ (PayGuestOrderSerializer). */
export function contactErrors({ full_name, phone, email }: Contact): ApiErrors {
  const errors: ApiErrors = {};
  if (!PHONE_DIGITS.test(phone.normalize("NFKC").replace(/\D/g, ""))) errors.phone = "Утасны дугаар 8 оронтой байх ёстой.";
  if (!EMAIL.test(email.trim())) errors.email = "Зөв имэйл хаяг оруулна уу.";
  for (const [field, value] of Object.entries({ full_name, phone, email })) {
    if (!value.trim()) errors[field] = "Энэ талбарыг бөглөнө үү.";
  }
  return errors;
}

/** Нэвтрэхгүйгээр захиалах хүний холбоо барих мэдээлэл — тасалбар энэ имэйл рүү очно. */
export default function GuestContact({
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
    <div className={t.block}>
      <h2 className={t.heading}>{tr("Холбоо барих мэдээлэл", "Contact details")}</h2>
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
      <p className={t.note}>
        {tr("Бүртгэлтэй юу?", "Have an account?")}{" "}
        <button type="button" className={t.link} onClick={() => openAuth("login")}>
          {tr("Нэвтрэх", "Log in")}
        </button>{" "}
        {tr(
          "— дансаар шилжүүлж болох бөгөөд тасалбар тань «Миний тасалбар» хэсэгт хадгалагдана.",
          "to pay by bank transfer and keep your ticket under “My tickets”.",
        )}
      </p>
    </div>
  );
}
