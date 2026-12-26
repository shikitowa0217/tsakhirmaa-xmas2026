"use client";

import Link from "next/link";
import { useLayoutEffect, useState } from "react";
import { ApiError, errorText, type ApiErrors, type PaymentMethod, type QPayInvoice, type TicketOrder } from "@/lib/api";
import { useLang } from "@/lib/lang";
import { useOrders } from "@/lib/orders";
import { useOrderActions, type Contact, type Order } from "@/lib/ticketOrders";
import s from "../landing/Section.module.css";
import { FormError } from "../ui/Field";
import BankTransfer from "./BankTransfer";
import t from "./Checkout.module.css";
import GuestContact, { contactErrors } from "./GuestContact";
import OrderSummary from "./OrderSummary";
import PaymentMethodPicker from "./PaymentMethodPicker";
import PromoCodeField from "./PromoCodeField";
import QPayDialog from "./QPayDialog";
import { useCancelOrder } from "./useCancelOrder";

const CONTACT_FIELDS = ["full_name", "phone", "email"] as const;

/** Төлбөр хүлээж буй захиалга: зүүн талд төлбөрийн хэрэгсэл, баруун талд захиалгын мэдээлэл. */
export default function CheckoutForm({
  order,
  onChange,
  onLeave,
}: {
  order: Order;
  onChange: (order: TicketOrder) => void;
  onLeave: () => void;
}) {
  const { t: tr } = useLang();
  const { cancelInBackground } = useOrders();
  const actions = useOrderActions(order);
  const cancellation = useCancelOrder({ code: order.payment_code, request: actions.cancel, onCancelled: onLeave });
  const isGuest = order.guestToken !== null;
  const [method, setMethod] = useState<PaymentMethod>(order.payment_method || (order.payment.qpay || isGuest ? "qpay" : "bank"));
  const [contact, setContact] = useState<Contact>({ full_name: order.full_name, phone: order.phone, email: order.email });
  const [errors, setErrors] = useState<ApiErrors>({});
  const [busy, setBusy] = useState(false);
  const [qrOpen, setQrOpen] = useState(false);
  const [invoice, setInvoice] = useState<QPayInvoice | null>(null);

  // Next.js энэ хуудсыг устгалгүй нуудаг (Activity) — буцаж ирэхэд QR цонх өөрөө нээгдэхгүй.
  useLayoutEffect(() => () => setQrOpen(false), []);

  const isFree = order.amount_due === 0;
  const awaitingTransfer = method === "bank" && order.payment_method === "bank";

  const pay = async () => {
    const invalid = isGuest ? contactErrors(contact) : {};
    setErrors(invalid);
    if (Object.keys(invalid).length > 0) return;
    setBusy(true);
    // Цонхыг шууд нээнэ, QR нь ирмэгцээ дотор нь гарна.
    setQrOpen(method === "qpay" && !isFree);
    try {
      const { qpay_invoice, ...updated } = await actions.pay(method, contact);
      setInvoice(qpay_invoice);
      onChange(updated);
    } catch (e) {
      setQrOpen(false);
      setErrors(e instanceof ApiError ? e.errors : { detail: "Алдаа гарлаа." });
    } finally {
      setBusy(false);
    }
  };

  const leaveUnpaid = () => {
    cancelInBackground(order, actions.cancel);
    onLeave();
  };
  // Төлж эхэлсэн бол мөнгө нь замд яваа байж болох тул эхлээд асууна.
  const goBack = order.payment_method ? cancellation.cancel : leaveUnpaid;
  const invalidContact = CONTACT_FIELDS.some((field) => errors[field]);

  return (
    <div className={t.columns}>
      {cancellation.dialog}
      {qrOpen && (
        <QPayDialog
          order={order}
          invoice={invoice}
          checkPayment={actions.checkPayment}
          onPaid={onChange}
          onClose={() => setQrOpen(false)}
        />
      )}

      <div className={`${s.card} ${t.main}`}>
        {!isFree && (
          <PaymentMethodPicker value={method} onChange={setMethod} qpayAvailable={order.payment.qpay} bankAvailable={!isGuest} />
        )}
        {isGuest && <GuestContact value={contact} onChange={setContact} errors={errors} />}
        {awaitingTransfer ? <BankTransfer order={order} /> : <PaymentNote method={method} isFree={isFree} email={isGuest ? "" : order.email} />}
      </div>

      <OrderSummary
        order={order}
        method={method}
        promo={<PromoCodeField order={order} applyPromo={actions.applyPromo} onChange={onChange} />}
        actions={
          <>
            <FormError>
              {errorText(errors.detail) ??
                errorText(errors.method) ??
                (invalidContact ? tr("Нэр, утас, имэйлээ шалгана уу.", "Please check your name, phone number and email.") : undefined)}
            </FormError>
            <FormError>{cancellation.error}</FormError>
            <div className={t.buttons}>
              {order.can_cancel && (
                <button type="button" className="btn btn-ghost" onClick={goBack} disabled={cancellation.busy || busy}>
                  {awaitingTransfer ? tr("Цуцлах", "Cancel order") : tr("Буцах", "Back")}
                </button>
              )}
              {awaitingTransfer ? (
                <Link href="/tickets/my" className="btn btn-primary">
                  {tr("Миний тасалбар", "My tickets")}
                </Link>
              ) : (
                <button type="button" className="btn btn-primary" onClick={pay} disabled={busy || cancellation.busy}>
                  {isFree ? tr("Тасалбар авах", "Get ticket") : tr("Төлбөр төлөх", "Pay")}
                </button>
              )}
            </div>
            {isGuest && <TermsNote />}
          </>
        }
      />
    </div>
  );
}

/** Сонгосон аргаар төлөхөд юу болох, тасалбар хаана очих тухай. */
function PaymentNote({ method, isFree, email }: { method: PaymentMethod; isFree: boolean; email: string }) {
  const { t: tr } = useLang();
  return (
    <p className={t.note}>
      {!isFree && method === "bank" && (
        <>
          {tr(
            "«Төлбөр төлөх» дарахад шилжүүлэх данс, гүйлгээний утга гарч, захиалга 12 цаг хүчинтэй болно.",
            "After you press “Pay”, you will see the bank account and transfer description, and your order is held for 12 hours.",
          )}{" "}
        </>
      )}
      {email ? (
        <>
          {tr("Тасалбарын QR", "Your ticket QR code will be sent to")} <b>{email}</b>{" "}
          {tr("хаяг руу илгээгдэж, «Миний тасалбар» хэсэгт харагдана.", "and shown under “My tickets”.")}
        </>
      ) : (
        tr(
          "Төлмөгц QR тасалбар тань энэ дэлгэц дээр шууд гарч, имэйлээр мөн очно.",
          "As soon as you pay, your QR ticket appears on this screen and is also sent to your email.",
        )
      )}
    </p>
  );
}

function TermsNote() {
  const { t: tr } = useLang();
  return (
    <p className={t.note}>
      {tr("Захиалснаар та", "By ordering, you agree to the")}{" "}
      <Link href="/terms" target="_blank">
        {tr("Үйлчилгээний нөхцөл", "Terms of service")}
      </Link>{" "}
      {tr("болон", "and the")}{" "}
      <Link href="/privacy" target="_blank">
        {tr("Нууцлалын бодлого", "Privacy policy")}
      </Link>
      {tr("-г зөвшөөрнө.", ".")}
    </p>
  );
}
