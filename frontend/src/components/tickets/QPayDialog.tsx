"use client";

import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { ApiError, errorText, type QPayInvoice, type TicketOrder } from "@/lib/api";
import { money } from "@/lib/format";
import { useLang } from "@/lib/lang";
import type { OpenOrder, OrderActions } from "@/lib/ticketOrders";
import s from "../landing/Section.module.css";
import { FormError } from "../ui/Field";
import Countdown from "./Countdown";
import t from "./QPayDialog.module.css";

const messageOf = (e: unknown) => (e instanceof ApiError && errorText(e.errors.detail)) || "Алдаа гарлаа.";

/** QPay-ээр төлөх цонх: QR, утсанд банкны аппын товчнууд, үлдсэн хугацаа, «Гүйлгээг шалгах». */
export default function QPayDialog({
  order,
  actions,
  onPaid,
  onClose,
}: {
  order: OpenOrder;
  actions: OrderActions;
  onPaid: (order: TicketOrder) => void;
  onClose: () => void;
}) {
  const { t: tr } = useLang();
  const ref = useRef<HTMLDialogElement>(null);
  const [invoice, setInvoice] = useState<QPayInvoice | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  // Хуудас солигдоход Next.js энэ component-ыг устгалгүй нуудаг (Activity) — цонхыг хаахгүй бол дараагийн хуудас дарагдахгүй.
  useLayoutEffect(() => {
    const dialog = ref.current;
    if (dialog && !dialog.open) dialog.showModal();
    return () => dialog?.close();
  }, []);

  useEffect(() => {
    let active = true;
    actions
      .openInvoice()
      .then((created) => active && setInvoice(created))
      .catch((e) => active && setError(messageOf(e)));
    return () => {
      active = false;
    };
    // actions нэвтрэлтийн token шинэчлэгдэхэд солигддог — нэхэмжлэхийг дахин үүсгэхгүй.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [attempt]);

  const retry = () => {
    setError("");
    setAttempt((n) => n + 1);
  };

  return (
    <dialog
      ref={ref}
      className={t.dialog}
      aria-labelledby="qpay-title"
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
    >
      <div className={t.panel}>
        <button type="button" className={t.close} onClick={onClose} aria-label={tr("Хаах", "Close")}>
          ✕
        </button>
        <div className={t.body}>
          <header className={t.head}>
            <span className={s.eyebrow}>QPay</span>
            <h2 id="qpay-title">{tr("Төлбөр төлөх", "Pay now")}</h2>
            <p className={t.hint}>
              {tr("Дараах QR-г", "Scan this QR code with")} <b>{tr("өөрийн аль ч банкны", "any banking app")}</b>{" "}
              {tr("апп-аар уншуулан төлбөрөө төлнө үү.", "to pay.")}
            </p>
          </header>

          {error && (
            <>
              <FormError>{error}</FormError>
              <button type="button" className="btn btn-ghost" onClick={retry}>
                {tr("Дахин оролдох", "Try again")}
              </button>
            </>
          )}
          {!error && !invoice && <p className={t.loading}>{tr("QR үүсгэж байна...", "Creating the QR code...")}</p>}

          {invoice && (
            <>
              {/* base64 зураг тул next/image-ийн optimization хэрэггүй. */}
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img className={t.qr} src={`data:image/png;base64,${invoice.qr_image}`} alt={tr("QPay QR код", "QPay QR code")} width={240} height={240} />
              <strong className={t.amount}>{money(invoice.amount)}</strong>
              <BankLinks links={invoice.bank_links} />
            </>
          )}
        </div>

        <footer className={t.foot}>
          <p className={t.countdown}>
            <span>{tr("Захиалга цуцлагдахад:", "Order expires in:")}</span>
            <Countdown deadline={order.deadline} />
          </p>
          {invoice && <CheckPayment check={actions.checkPayment} onPaid={onPaid} />}
        </footer>
      </div>
    </dialog>
  );
}

function CheckPayment({ check, onPaid }: { check: OrderActions["checkPayment"]; onPaid: (order: TicketOrder) => void }) {
  const { t: tr } = useLang();
  const [busy, setBusy] = useState(false);
  const [unpaid, setUnpaid] = useState(false);
  const [error, setError] = useState("");

  const submit = async () => {
    setBusy(true);
    setUnpaid(false);
    setError("");
    try {
      const order = await check();
      if (order.status === "paid") onPaid(order);
      else setUnpaid(true);
    } catch (e) {
      setError(messageOf(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <button type="button" className="btn btn-primary" onClick={submit} disabled={busy}>
        {busy ? tr("Шалгаж байна...", "Checking...") : tr("Гүйлгээг шалгах", "Check payment")}
      </button>
      <FormError>{error}</FormError>
      <p className={t.hint} role="status">
        {unpaid
          ? tr(
              "Төлбөр хараахан орж ирээгүй байна. Төлсөн бол дахин бүү төлөөрэй — түр хүлээгээд шалгана уу.",
              "We haven't received the payment yet. If you have paid, please do not pay again — wait a moment and check once more.",
            )
          : tr("Төлмөгц тасалбар тань автоматаар баталгаажина.", "Your ticket is confirmed automatically after you pay.")}
      </p>
    </>
  );
}

/** Банкны аппын холбоос зөвхөн утас, таблетад ажиллах тул тэнд л харагдана (CSS). */
function BankLinks({ links }: { links: QPayInvoice["bank_links"] }) {
  const { t: tr } = useLang();
  if (links.length === 0) return null;
  return (
    <div className={t.banks}>
      <p className={t.hint}>{tr("Эсвэл банкны аппаа сонгоно уу", "Or choose your banking app")}</p>
      <ul>
        {links.map((bank) => (
          <li key={bank.link}>
            <a href={bank.link}>
              <BankLogo src={bank.logo} name={bank.name} />
              <span>{tr(bank.description || bank.name, bank.name)}</span>
            </a>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Банкны лого. Ачаалагдахгүй бол эвдэрсэн зургийн оронд нэрийн эхний үсгийг харуулна. */
function BankLogo({ src, name }: { src: string; name: string }) {
  const [failed, setFailed] = useState(false);
  if (!src || failed) {
    return (
      <span className={t.logoFallback} aria-hidden="true">
        {name.charAt(0).toUpperCase()}
      </span>
    );
  }
  // eslint-disable-next-line @next/next/no-img-element
  return <img src={src} alt="" width={36} height={36} loading="lazy" onError={() => setFailed(true)} />;
}
