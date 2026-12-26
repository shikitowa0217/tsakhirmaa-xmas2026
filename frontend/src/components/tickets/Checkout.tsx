"use client";

import Link from "next/link";
import { useLang } from "@/lib/lang";
import s from "../landing/Section.module.css";
import CheckoutForm from "./CheckoutForm";
import OpenOrderScreen from "./OpenOrderScreen";
import t from "./TicketOrder.module.css";

/** Тасалбар захиалах 2-р алхам (/tickets/checkout): төлбөрийн хэрэгсэл сонгож төлнө. */
export default function CheckoutPage() {
  const { t: tr } = useLang();
  return (
    <section className={`container ${t.page}`} aria-labelledby="checkout-title">
      <div className={s.head}>
        <span className={s.eyebrow}>{tr("Тасалбар", "Tickets")}</span>
        <h1 id="checkout-title" className={s.title}>
          {tr("Төлбөр төлөх", "Payment")}
        </h1>
      </div>
      <OpenOrderScreen awaiting={CheckoutForm} empty={<NoOrder />} />
    </section>
  );
}

function NoOrder() {
  const { t: tr } = useLang();
  return (
    <div className={`${s.card} ${t.result}`}>
      <p>{tr("Танд төлөх захиалга алга.", "You have no order to pay for.")}</p>
      <div className={t.resultActions}>
        <Link href="/tickets" className="btn btn-primary">
          {tr("Тасалбар захиалах", "Order tickets")}
        </Link>
      </div>
    </div>
  );
}
