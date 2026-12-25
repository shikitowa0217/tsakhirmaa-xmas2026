"use client";

import { useEffect, useState } from "react";
import { ApiError, errorText, type QPayInvoice, type Registration } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { money } from "@/lib/format";
import { useLang } from "@/lib/lang";
import { FormError } from "./Field";
import s from "./QPayPanel.module.css";

/** Манай серверээс бүртгэлийн төлбөрийг асуух давтамж (QPay руу хүсэлт явахгүй). */
const STATUS_POLL_MS = 5_000;

/** QPay QR (компьютерт) ба банкны аппын товчнууд (утсанд). Төлбөр бүртгэгдмэгц шинэ бүртгэлийг дээш дамжуулна. */
export default function QPayPanel({ reg, onPaymentChanged }: {
  reg: Registration;
  onPaymentChanged: (r: Registration) => void;
}) {
  const { authApi } = useAuth();
  const { t } = useLang();
  const { payment_code: code, paid_amount: paidAmount } = reg;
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
    // authApi token шинэчлэгдэхэд солигдож болно — нэхэмжлэхийг дахин үүсгэхгүй.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [code, attempt]);

  useEffect(() => {
    if (!invoice) return;
    let active = true;
    const checkPayment = async () => {
      if (document.visibilityState !== "visible") return;
      try {
        const { registration } = await authApi<{ registration: Registration | null }>("/optcg/registration/");
        const changed = registration && (registration.status !== "pending" || registration.paid_amount !== paidAmount);
        if (active && changed) onPaymentChanged(registration);
      } catch {
        // Сүлжээ тасарсан — дараагийн удаа дахин оролдоно.
      }
    };
    const timer = setInterval(checkPayment, STATUS_POLL_MS);
    // Банкны аппаас буцаж ирмэгц хүлээлгүй шалгана.
    document.addEventListener("visibilitychange", checkPayment);
    return () => {
      active = false;
      clearInterval(timer);
      document.removeEventListener("visibilitychange", checkPayment);
    };
  }, [invoice, paidAmount, authApi, onPaymentChanged]);

  const retry = () => {
    setError("");
    setAttempt((n) => n + 1);
  };

  return (
    <section className={s.panel} aria-labelledby="qpay-title">
      <div className={s.head}>
        <h3 id="qpay-title">{t("QPay-ээр төлөх", "Pay with QPay")}</h3>
        {invoice && <strong className={s.amount}>{money(invoice.amount)}</strong>}
      </div>
      {invoice && Number(invoice.surcharge) > 0 && (
        <p>
          {t("Хураамж", "Entry fee")} {money(reg.remaining_amount)} + {t("QPay шимтгэл", "QPay fee")} {money(invoice.surcharge)}
        </p>
      )}

      {error && (
        <>
          <FormError>{error}</FormError>
          <button type="button" className="btn" onClick={retry}>{t("Дахин оролдох", "Try again")}</button>
        </>
      )}
      {!error && !invoice && <p>{t("QR үүсгэж байна...", "Creating the QR code...")}</p>}

      {invoice && (
        <>
          <div className={s.qr}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={`data:image/png;base64,${invoice.qr_image}`} alt={t("QPay QR код", "QPay QR code")} width={220} height={220} />
            <p>{t("Банкны аппаараа уншуулна уу", "Scan with your banking app")}</p>
          </div>
          {invoice.bank_links.length > 0 && (
            <div className={s.banks}>
              <p>{t("Банкны аппаа сонгоно уу", "Choose your banking app")}</p>
              <ul>
                {invoice.bank_links.map((bank) => (
                  <li key={bank.link}>
                    <a href={bank.link}>
                      <BankLogo src={bank.logo} name={bank.name} />
                      <span>{t(bank.description || bank.name, bank.name)}</span>
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          )}
          <p role="status">
            {t(
              "Төлсний дараа бүртгэл тань автоматаар баталгаажина. Дахин бүү төлөөрэй.",
              "Your entry is confirmed automatically after you pay. Please do not pay twice.",
            )}
          </p>
        </>
      )}
    </section>
  );
}

/** Банкны лого. Ачаалагдахгүй бол эвдэрсэн зургийн оронд нэрийн эхний үсгийг харуулна. */
function BankLogo({ src, name }: { src: string; name: string }) {
  const [failed, setFailed] = useState(false);
  if (!src || failed) return <span className={s.logoFallback} aria-hidden="true">{name.charAt(0).toUpperCase()}</span>;
  // eslint-disable-next-line @next/next/no-img-element
  return <img src={src} alt="" width={36} height={36} loading="lazy" onError={() => setFailed(true)} />;
}
