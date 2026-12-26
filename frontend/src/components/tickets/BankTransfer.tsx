"use client";

import type { TicketOrder } from "@/lib/api";
import { dateTime, money } from "@/lib/format";
import { useLang } from "@/lib/lang";
import { trMsg } from "@/lib/messages";
import CopyCode from "../ui/CopyCode";
import t from "./BankTransfer.module.css";

/** Дансаар шилжүүлэх мэдээлэл: данс, дүн, гүйлгээний утга. */
export default function BankTransfer({ order }: { order: TicketOrder }) {
  const { lang, t: tr } = useLang();
  const p = order.payment;

  return (
    <>
      <div className={t.box}>
        <dl className={t.grid}>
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
          </div>
          <div>
            <dt>{tr("Гүйлгээний утга", "Transfer description")}</dt>
            <dd>
              <CopyCode code={order.payment_code} large />
              <small>{tr("Зөвхөн энэ 6 оронтой кодыг бичнэ үү", "Write only this 6-character code")}</small>
            </dd>
          </div>
        </dl>
        {p.iban && (
          <p className={t.iban}>
            {tr("Бусад банкнаас", "From other banks")}: IBAN <CopyCode code={p.iban} small />
          </p>
        )}
      </div>

      <div className={t.notice} role="status">
        <strong>{tr(`${dateTime(order.expires_at)}-с өмнө төлнө үү.`, `Please pay before ${dateTime(order.expires_at)}.`)}</strong>
        <span>
          {tr(
            "Энэ хугацаанд төлбөр орохгүй бол захиалга автоматаар цуцлагдана. Төлбөр 2–3 цагийн дотор баталгаажмагц тасалбарын QR",
            "If we don't receive the payment by then, the order is cancelled automatically. Once your payment is confirmed (within 2–3 hours), the ticket QR code is sent to",
          )}{" "}
          <b>{order.email}</b>{" "}
          {tr("хаяг руу илгээгдэж, «Миний тасалбар» хэсэгт харагдана.", "and shown under “My tickets”.")}
        </span>
      </div>
    </>
  );
}
