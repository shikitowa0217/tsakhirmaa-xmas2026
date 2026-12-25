"use client";

import { useEffect, useState } from "react";
import { ApiError, errorText, type QPayInvoice, type TicketOrder } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { money } from "@/lib/format";
import { useLang } from "@/lib/lang";
import { useRouter } from "next/navigation";
import { FormError } from "../ui/Field";
import t from "./QPayPanel.module.css";

/** Манай серверээс захиалгын төлөвийг асуух давтамж (QPay руу хүсэлт явахгүй). */
const STATUS_POLL_MS = 5_000;

/** QPay QR (компьютерт) ба банкны аппын товчнууд (утсанд). Төлөгдмөгц «Миний тасалбар» руу шилжинэ. */
export default function QPayPanel({ order, onSettled }: { order: TicketOrder; onSettled: () => void }) {
  const { authApi } = useAuth();
  const { t: tr } = useLang();
  const router = useRouter();
  const code = order.payment_code;
  const [invoice, setInvoice] = useState<QPayInvoice | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    authApi<QPayInvoice>(`/payments/qpay/orders/${code}/`, { method: "POST" })
      .then((created) => active && setInvoice(created))
      .catch((e) => active && setError((e instanceof ApiError && errorText(e.errors.detail)) || "Алдаа гарлаа."));
    return () => {
      active = false;
    };
    // authApi token шинэчлэгдэхэд солигддог — нэхэмжлэхийг дахин үүсгэхгүй.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [code, attempt]);

  useEffect(() => {
    if (!invoice) return;
    let active = true;
    const checkStatus = async () => {
      if (document.visibilityState !== "visible") return;
      try {
        const orders = await authApi<TicketOrder[]>("/tickets/my/");
        const status = orders.find((o) => o.payment_code === code)?.status;
        if (!active || status === "pending") return;
        if (status === "paid") router.push("/tickets/my");
        else onSettled();
      } catch {
        // Сүлжээ тасарсан — дараагийн удаа дахин оролдоно.
      }
    };
    const timer = setInterval(checkStatus, STATUS_POLL_MS);
    // Банкны аппаас буцаж ирмэгц хүлээлгүй шалгана.
    document.addEventListener("visibilitychange", checkStatus);
    return () => {
      active = false;
      clearInterval(timer);
      document.removeEventListener("visibilitychange", checkStatus);
    };
  }, [invoice, code, authApi, onSettled, router]);

  const retry = () => {
    setError("");
    setAttempt((n) => n + 1);
  };

  return (
    <div className={t.panel}>
      <div className={t.head}>
        <strong>{tr("QPay-ээр төлөх", "Pay with QPay")}</strong>
        {invoice && <span className={t.amount}>{money(invoice.amount)}</span>}
      </div>
      {invoice && Number(invoice.surcharge) > 0 && (
        <p className={t.hint}>
          {tr("Тасалбар", "Ticket")} {money(order.amount_due)} + {tr("QPay шимтгэл", "QPay fee")} {money(invoice.surcharge)}
        </p>
      )}

      {error && (
        <>
          <FormError>{error}</FormError>
          <button type="button" className="btn btn-ghost" onClick={retry}>
            {tr("Дахин оролдох", "Try again")}
          </button>
        </>
      )}
      {!error && !invoice && <p className={t.hint}>{tr("QR үүсгэж байна...", "Creating the QR code...")}</p>}

      {invoice && (
        <>
          <div className={t.qr}>
            {/* base64 зураг тул next/image-ийн optimization хэрэггүй. */}
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={`data:image/png;base64,${invoice.qr_image}`} alt={tr("QPay QR код", "QPay QR code")} width={220} height={220} />
            <p className={t.hint}>{tr("Банкны аппаараа уншуулна уу", "Scan with your banking app")}</p>
          </div>
          {invoice.bank_links.length > 0 && (
            <div className={t.banks}>
              <p className={t.hint}>{tr("Банкны аппаа сонгоно уу", "Choose your banking app")}</p>
              <ul>
                {invoice.bank_links.map((bank) => (
                  <li key={bank.link}>
                    <a href={bank.link}>
                      <BankLogo src={bank.logo} name={bank.name} />
                      <span>{tr(bank.description || bank.name, bank.name)}</span>
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          )}
          <p className={t.hint} role="status">
            {tr(
              "Төлсний дараа тасалбар тань автоматаар баталгаажина. Дахин бүү төлөөрэй.",
              "Your ticket is confirmed automatically after you pay. Please do not pay twice.",
            )}
          </p>
        </>
      )}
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
