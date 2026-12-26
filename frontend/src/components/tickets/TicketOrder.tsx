"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { ApiError, errorText, type EventData, type TicketType } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { money } from "@/lib/format";
import { useLang } from "@/lib/lang";
import { useOrders } from "@/lib/orders";
import { useOrderActions } from "@/lib/ticketOrders";
import { useEvent } from "@/lib/useEvent";
import s from "../landing/Section.module.css";
import { FormError } from "../ui/Field";
import Countdown from "./Countdown";
import OpenOrderScreen, { type AwaitingProps } from "./OpenOrderScreen";
import t from "./TicketOrder.module.css";
import TicketTypeCard, { canBuy } from "./TicketTypeCard";
import { useCancelOrder } from "./useCancelOrder";

const CHECKOUT = "/tickets/checkout";

/**
 * Тасалбар захиалах 1-р алхам (/tickets): төрөл, тоо сонгоно → захиалга үүсч төлбөрийн хуудас (/tickets/checkout) руу шилжинэ.
 * Төлөгдөөгүй захиалгатай бол түүнийг, зочны төлөгдсөн захиалга байвал QR тасалбарыг нь харуулна.
 */
export default function TicketOrderPage() {
  const { data, error } = useEvent();
  const { t: tr } = useLang();

  return (
    <section id="tickets" className={`container ${t.page}`} aria-labelledby="tickets-title">
      <div className={s.head}>
        <span className={s.eyebrow}>{tr("Тасалбар", "Tickets")}</span>
        <h1 id="tickets-title" className={s.title}>
          {tr("Тасалбар захиалах", "Order tickets")}
        </h1>
        <p className={s.lead}>
          {tr(
            "Тасалбарынхаа тоог сонгоод худалдан авах товчийг дарна уу. Төлбөрөө дараагийн хуудсанд төлнө.",
            "Choose how many tickets you want and press Buy. You pay on the next page.",
          )}
        </p>
      </div>
      <OpenOrderScreen awaiting={UnpaidOrder} empty={<TicketChoice data={data} failed={error} />} />
    </section>
  );
}

type Choice = { typeId: number; quantity: number };

/** Хуудас нээгдэхэд худалдаанд байгаа эхний төрөл 1 ширхэгээр сонгогдсон байна. */
function initialChoice(types: TicketType[]): Choice | null {
  const first = types.find(canBuy);
  return first ? { typeId: first.id, quantity: 1 } : null;
}

function TicketChoice({ data, failed }: { data: EventData | null; failed: boolean }) {
  const { user } = useAuth();
  const { t: tr } = useLang();
  const router = useRouter();
  const { create, save, reload } = useOrders();
  // Нэг захиалга нэг төрлийн тасалбартай тул өөр төрөл дээр тоо сонгоход өмнөх нь арилна. Хараахан сонгоогүй бол null.
  const [picked, setPicked] = useState<Choice | null>(null);
  const [error, setError] = useState("");
  const [isCreating, setIsCreating] = useState(false);
  const [isLeaving, startLeaving] = useTransition();
  const busy = isCreating || isLeaving;

  if (failed) return <div className={`${s.card} ${s.soon}`}>{tr("Мэдээлэл ачаалж чадсангүй.", "Could not load the information.")}</div>;
  if (!data) return <div className={`${s.card} ${s.soon}`}>{tr("Ачаалж байна...", "Loading...")}</div>;
  const types = data.ticket_types;
  if (types.length === 0) {
    return <div className={`${s.card} ${s.soon}`}>{tr("Тасалбарын худалдаа тун удахгүй эхэлнэ.", "Ticket sales will start soon.")}</div>;
  }

  const choice = picked ?? initialChoice(types);
  const chosen = types.find((type) => type.id === choice?.typeId && canBuy(type));
  const quantity = chosen && choice ? choice.quantity : 0;

  const buy = async () => {
    if (!chosen) return;
    setIsCreating(true);
    setError("");
    try {
      const order = await create(chosen.id, quantity);
      startLeaving(() => {
        save(order);
        router.push(CHECKOUT);
      });
    } catch (e) {
      // Өөр таб/төхөөрөмжөөс захиалсан бол тэр захиалга нь энэ хуудсанд гарч ирнэ.
      if (e instanceof ApiError && e.errors.pending_code) await reload();
      else setError(orderError(e));
    } finally {
      setIsCreating(false);
    }
  };

  return (
    <div className={types.length > 1 ? t.choice : `${t.choice} ${t.single}`}>
      <div className={t.grid}>
        {types.map((type) => (
          <TicketTypeCard
            key={type.id}
            type={type}
            quantity={type.id === chosen?.id ? quantity : 0}
            onChange={(next) => setPicked({ typeId: type.id, quantity: next })}
          />
        ))}
      </div>
      {types.length > 1 && (
        <p className={t.who}>{tr("Нэг захиалгаар нэг төрлийн тасалбар авна.", "Each order can contain one type of ticket.")}</p>
      )}

      {user || data.payment.qpay ? (
        <>
          <FormError>{error}</FormError>
          <div className={`${s.card} ${t.buy}`}>
            <p className={t.total}>
              <span>{tr("Нийт", "Total")}</span>
              <strong>{money((chosen?.price ?? 0) * quantity)}</strong>
            </p>
            <button type="button" className="btn btn-primary" onClick={buy} disabled={quantity === 0 || busy}>
              {busy ? tr("Захиалж байна...", "Placing order...") : tr("Худалдан авах", "Buy")}
            </button>
          </div>
        </>
      ) : (
        <LoginPrompt />
      )}
    </div>
  );
}

function orderError(e: unknown): string {
  const errors = e instanceof ApiError ? e.errors : {};
  return errorText(errors.detail) ?? errorText(errors.quantity) ?? errorText(errors.ticket_type) ?? "Алдаа гарлаа.";
}

/** Төлж дуусаагүй захиалга: төлбөр рүү үргэлжлүүлэх эсвэл цуцалж шинээр сонгох. */
function UnpaidOrder({ order, onLeave }: AwaitingProps) {
  const { t: tr } = useLang();
  const { cancel: request } = useOrderActions(order);
  const { cancel, busy, error, dialog } = useCancelOrder({ code: order.payment_code, request, onCancelled: onLeave });

  return (
    <div className={`${s.card} ${t.result}`}>
      {dialog}
      <div>
        <span className={s.eyebrow}>{tr("Төлбөр хүлээгдэж байна", "Awaiting payment")}</span>
        <h2 className={t.formTitle}>
          {tr(order.ticket_type_name, order.ticket_type_name_en)} × {order.quantity} — {money(order.amount_due)}
        </h2>
      </div>
      <p className={t.who}>
        {tr("Захиалга цуцлагдахад:", "Order expires in:")}{" "}
        <strong>
          <Countdown deadline={order.deadline} />
        </strong>
      </p>
      <FormError>{error}</FormError>
      <div className={t.resultActions}>
        <Link href={CHECKOUT} className="btn btn-primary">
          {tr("Төлбөр төлөх", "Pay")}
        </Link>
        {order.can_cancel && (
          <button type="button" className="btn btn-ghost" onClick={cancel} disabled={busy}>
            {busy ? tr("Цуцалж байна...", "Cancelling...") : tr("Захиалга цуцлах", "Cancel order")}
          </button>
        )}
      </div>
    </div>
  );
}

/** QPay идэвхгүй үед нэвтрэхгүйгээр захиалах боломжгүй. */
function LoginPrompt() {
  const { openAuth } = useAuth();
  const { t: tr } = useLang();
  return (
    <div className={`${s.card} ${t.result}`}>
      <strong className={t.formTitle}>{tr("Захиалахын тулд нэвтэрнэ үү", "Log in to order")}</strong>
      <p className={t.who}>
        {tr(
          "Тасалбарыг зөвхөн бүртгэлтэй хэрэглэгч захиална. Бүртгүүлэхдээ имэйл, утсаа нэг удаагийн кодоор баталгаажуулна. Тасалбар тань «Миний тасалбар» хэсэгт хадгалагдана.",
          "Only registered users can order tickets. When you sign up, you verify your email and phone with a one-time code. Your ticket is saved under “My tickets”.",
        )}
      </p>
      <div className={t.resultActions}>
        <button type="button" className="btn btn-primary" onClick={() => openAuth("login")}>
          {tr("Нэвтрэх", "Log in")}
        </button>
        <button type="button" className="btn btn-ghost" onClick={() => openAuth("register")}>
          {tr("Бүртгүүлэх", "Sign up")}
        </button>
      </div>
    </div>
  );
}
