"use client";

import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { ApiError, errorText, type ApiErrors, type Info, type Registration } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { money } from "@/lib/format";
import { useLang } from "@/lib/lang";
import { trMsg } from "@/lib/messages";
import CopyCode from "./CopyCode";
import Field, { FormError } from "./Field";
import PaymentMethodPicker, { type PaymentMethod } from "./PaymentMethodPicker";
import QPayPanel from "./QPayPanel";
import s from "./Register.module.css";

type Mine = { registration: Registration | null; cancelled: boolean };

/** Нэвтрээгүй → бүртгүүлэх маягт → төлбөр → баталгаажсан: бүгд энэ нэг хэсэгт. */
export default function Register({ info, left, onChanged }: { info: Info; left: number | null; onChanged: () => void }) {
  const { user, ready, openAuth, authApi } = useAuth();
  const { t } = useLang();
  const [loaded, setLoaded] = useState<{ userId: number; mine: Mine | null } | null>(null);
  const [editing, setEditing] = useState(false);

  useEffect(() => {
    if (!user) return;
    let stale = false;
    authApi<Mine>("/optcg/registration/")
      .then((mine) => !stale && setLoaded({ userId: user.id, mine }))
      .catch(() => !stale && setLoaded({ userId: user.id, mine: null }));
    return () => {
      stale = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.id]);

  const current = user && loaded?.userId === user.id ? loaded : null;
  const reg = current?.mine?.registration ?? null;

  const saved = (registration: Registration) => {
    if (user) setLoaded({ userId: user.id, mine: { registration, cancelled: false } });
    setEditing(false);
    onChanged();
  };

  let title = t("Тэмцээнд бүртгүүлэх", "Enter the tournament");
  let body: ReactNode;
  if (!ready || (user && !current)) {
    body = <p>{t("Ачаалж байна...", "Loading...")}</p>;
  } else if (user && current && !current.mine) {
    body = <p>{t("Бүртгэлийг тань ачаалж чадсангүй. Хуудсаа дахин ачаална уу.", "Could not load your registration. Please reload the page.")}</p>;
  } else if (reg && !editing) {
    title = reg.status === "paid" ? t("Суудал тань баталгаажсан", "Your seat is confirmed") : t("Хураамжаа төлөөрэй", "Pay your entry fee");
    body = <Registered reg={reg} onEdit={() => setEditing(true)} onPaymentChanged={saved} />;
  } else if (!reg && !info.is_accepting) {
    title = info.is_full ? t("Бүртгэл дүүрсэн", "Registration is full") : t("Бүртгэл хаалттай байна", "Registration is closed");
    body = (
      <p>
        {info.is_full
          ? t(`Бүх ${info.max_players} суудал дүүрсэн байна.`, `All ${info.max_players} seats are taken.`)
          : t("Бүртгэл нээгдэхэд энэ хуудаснаас бүртгүүлнэ.", "You can enter on this page when registration opens.")}
      </p>
    );
  } else if (!user) {
    body = (
      <>
        <p>
          {t(
            "Бүртгүүлэхийн тулд нэвтэрнэ үү. Cosplay X-Mas сайтын бүртгэл энд мөн хүчинтэй.",
            "Log in to enter. Your Cosplay X-Mas account works here too.",
          )}
        </p>
        <div className={s.actions}>
          <button type="button" className="btn btn-primary" onClick={() => openAuth("login")}>{t("Нэвтрэх", "Log in")}</button>
          <button type="button" className="btn" onClick={() => openAuth("register")}>{t("Шинэ бүртгэл үүсгэх", "Create an account")}</button>
        </div>
      </>
    );
  } else {
    if (reg) title = t("Мэдээллээ засах", "Edit your details");
    body = (
      <>
        {!reg && current?.mine?.cancelled && (
          <p className={s.note}>{t("Өмнөх бүртгэл тань цуцлагдсан. Дахин бүртгүүлж болно.", "Your previous registration was cancelled. You can enter again.")}</p>
        )}
        <PlayerForm
          key={reg?.id ?? "new"}
          reg={reg}
          fee={info.fee}
          onSaved={saved}
          onCancel={() => setEditing(false)}
        />
      </>
    );
  }

  const wide = !!reg && !editing;
  return (
    <div className={`${s.panel} ${wide ? s.wide : ""}`} data-wide={wide || undefined}>
      <h2>{title}</h2>
      {body}
      {!reg && info.is_accepting && left !== null && (
        <p className={s.seats}>{t(`${left} суудал үлдсэн`, left === 1 ? "1 seat left" : `${left} seats left`)}</p>
      )}
    </div>
  );
}

function PlayerForm({ reg, fee, onSaved, onCancel }: {
  reg: Registration | null;
  fee: number;
  onSaved: (r: Registration) => void;
  onCancel: () => void;
}) {
  const { user, authApi } = useAuth();
  const { t } = useLang();
  const [name, setName] = useState(reg?.team_name ?? user?.full_name ?? "");
  const [email, setEmail] = useState(reg?.contact_email ?? user?.email ?? "");
  const [phone, setPhone] = useState(reg?.contact_phone ?? user?.phone ?? "");
  const [errors, setErrors] = useState<ApiErrors>({});
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErrors({});
    try {
      onSaved(
        await authApi<Registration>("/optcg/registration/", {
          method: reg ? "PUT" : "POST",
          body: JSON.stringify({ team_name: name, contact_email: email, contact_phone: phone }),
        }),
      );
    } catch (err) {
      setErrors(err instanceof ApiError ? err.errors : { detail: "Алдаа гарлаа." });
      setBusy(false);
    }
  };

  return (
    <form className={s.form} onSubmit={submit} noValidate>
      <Field label={t("Тоглогчийн нэр", "Player name")} error={errorText(errors.team_name)}>
        <input value={name} onChange={(e) => setName(e.target.value)} maxLength={150} autoComplete="name" />
      </Field>
      <Field label={t("Имэйл", "Email")} error={errorText(errors.contact_email)}>
        <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" />
      </Field>
      <Field label={t("Утас", "Phone")} error={errorText(errors.contact_phone)}>
        <input type="tel" inputMode="numeric" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="99112233" autoComplete="tel" />
      </Field>
      {!reg && fee > 0 && (
        <p>
          {t(
            `Хураамж ${money(fee)}. Бүртгүүлмэгц төлбөрийн код, данс гарна.`,
            `The entry fee is ${money(fee)}. You will get a payment code and bank details right after you enter.`,
          )}
        </p>
      )}
      <FormError>{errorText(errors.non_field_errors) ?? errorText(errors.detail)}</FormError>
      <div className={s.actions}>
        <button type="submit" className="btn btn-primary" disabled={busy}>
          {busy ? t("Түр хүлээнэ үү...", "Please wait...") : reg ? t("Хадгалах", "Save") : t("Бүртгүүлэх", "Enter")}
        </button>
        {reg && <button type="button" className="btn" onClick={onCancel}>{t("Болих", "Cancel")}</button>}
      </div>
    </form>
  );
}

/** Бүртгэсний дараах хэсэг — xmas2026-ийн бүртгэл, төлбөрийн хуудастай ижил агуулга. */
function Registered({ reg, onEdit, onPaymentChanged }: {
  reg: Registration;
  onEdit: () => void;
  onPaymentChanged: (r: Registration) => void;
}) {
  const { lang, t } = useLang();
  const paid = reg.status === "paid";
  const percent = reg.amount_due ? Math.min(100, Math.round((reg.paid_amount / reg.amount_due) * 100)) : 100;

  const steps = [
    { label: t("Тэмцээнд бүртгүүлсэн", "Entered the tournament"), sub: reg.team_name, done: true },
    {
      label: t("Хураамж баталгаажсан", "Fee confirmed"),
      sub: paid
        ? t("Хураамж тань орсон", "We have received your fee")
        : t(`Үлдэгдэл ${money(reg.remaining_amount)}`, `${money(reg.remaining_amount)} remaining`),
      done: paid,
    },
    {
      label: t("Бүртгэл дууссан", "Registration complete"),
      sub: paid
        ? t("Тэмцээний өдөр багцаа аваад ирээрэй", "Bring your deck on the day of the tournament")
        : t("Хураамж баталгаажсаны дараа", "After your fee is confirmed"),
      done: paid,
    },
  ];
  const currentStep = steps.findIndex((step) => !step.done);

  return (
    <div className={s.registered}>
      <div className={s.who}>
        <div>
          <strong>{reg.team_name}</strong>
          <span>{reg.contact_phone} · {reg.contact_email}</span>
        </div>
        <span className={`${s.badge} ${paid ? s.good : ""}`}>{trMsg(lang, reg.status_label)}</span>
        {reg.can_edit && <button type="button" className="btn" onClick={onEdit}>{t("Мэдээллээ засах", "Edit your details")}</button>}
      </div>

      <ol className={s.steps}>
        {steps.map((step, i) => (
          <li
            key={step.label}
            className={step.done ? s.done : i === currentStep ? s.current : ""}
            aria-current={i === currentStep ? "step" : undefined}
          >
            <span className={s.dot} aria-hidden="true">{step.done ? "✓" : i + 1}</span>
            <span>
              <strong>{step.label}</strong>
              <small>{step.sub}</small>
            </span>
          </li>
        ))}
      </ol>

      {reg.amount_due > 0 && (
        <section className={s.fee} aria-labelledby="fee-title">
          <h3 id="fee-title">{t("Оролцогчийн хураамж", "Entry fee")}</h3>
          <dl className={s.summary}>
            <div>
              <dt>{t("Нийт", "Total")}</dt>
              <dd>{money(reg.amount_due)}</dd>
            </div>
            <div>
              <dt>{t("Төлсөн", "Paid")}</dt>
              <dd>{money(reg.paid_amount)}</dd>
            </div>
            <div>
              <dt>{t("Үлдэгдэл", "Remaining")}</dt>
              <dd className={reg.remaining_amount > 0 ? s.due : ""}>{money(reg.remaining_amount)}</dd>
            </div>
          </dl>
          <div
            className={s.progress}
            role="progressbar"
            aria-label={t("Төлсөн хувь", "Share of the fee paid")}
            aria-valuenow={percent}
            aria-valuemin={0}
            aria-valuemax={100}
          >
            <span style={{ width: `${percent}%` }} />
          </div>
        </section>
      )}

      {!paid && reg.amount_due > 0 && <Payment reg={reg} onPaymentChanged={onPaymentChanged} />}
    </div>
  );
}

/** QPay боломжтой бол төлөх аргаа сонгоно, үгүй бол зөвхөн дансны заавар. */
function Payment({ reg, onPaymentChanged }: { reg: Registration; onPaymentChanged: (r: Registration) => void }) {
  const [method, setMethod] = useState<PaymentMethod>("qpay");
  if (!reg.qpay) return <HowToPay reg={reg} />;
  return (
    <>
      <PaymentMethodPicker value={method} onChange={setMethod} />
      {/* Арга солиход ч төлөв шалгалт үргэлжлэхийн тулд устгахгүй, зөвхөн нууна. */}
      <div hidden={method === "bank"}>
        <QPayPanel key={reg.remaining_amount} reg={reg} onPaymentChanged={onPaymentChanged} />
      </div>
      {method === "bank" && <HowToPay reg={reg} />}
    </>
  );
}

function HowToPay({ reg }: { reg: Registration }) {
  const { lang, t } = useLang();
  const { bank } = reg;
  return (
    <section className={s.howto} aria-labelledby="howto-title">
      <h3 id="howto-title">{t("Хураамжаа хэрхэн төлөх вэ?", "How to pay the fee")}</h3>
      <div className={s.code}>
        <span>{t("Таны төлбөрийн код", "Your payment code")}</span>
        <CopyCode code={reg.payment_code} large />
      </div>
      {lang === "mn" ? (
        <ol>
          <li>Доорх данс руу <strong>{money(reg.remaining_amount)}</strong> шилжүүлнэ.</li>
          <li>
            Шилжүүлэхдээ <strong>гүйлгээний утга</strong> (тайлбар бичдэг хэсэг) дээр кодоо <strong>{reg.payment_code}</strong>{" "}
            гэж бичнэ. Ингэж бичвэл мөнгө таных гэдгийг бид мэднэ.
          </li>
          <li>Эцэг эх эсвэл өөр хүнээр шилжүүлүүлэх бол энэ кодыг заавал хэлж өгөөрэй.</li>
          <li>
            Код бичих боломжгүй бол гүйлгээний утга дээр <strong>утасны дугаараа</strong> бичээрэй. Ажилтан тэр дугаар руу
            залгаж хэний төлбөр болохыг тодруулна.
          </li>
          <li>
            Мөнгө орсны дараа зохион байгуулагч шалгаж баталгаажуулна. Шалгахад хэсэг хугацаа орж болно. Дээрх{" "}
            <strong>«Төлсөн»</strong> дүн нэмэгдвэл таны төлбөр бүртгэгдсэн гэсэн үг.
          </li>
        </ol>
      ) : (
        <ol>
          <li>Transfer <strong>{money(reg.remaining_amount)}</strong> to the account below.</li>
          <li>
            Write your code <strong>{reg.payment_code}</strong> in the <strong>transfer description</strong>. This is how we
            know the payment is yours.
          </li>
          <li>If a parent or someone else makes the transfer for you, be sure to give them this code.</li>
          <li>
            If you cannot write the code, write your <strong>phone number</strong> in the transfer description. Our staff will
            call that number to find out who the payment is for.
          </li>
          <li>
            Once the money arrives, the organizer checks and confirms it, which may take some time. When the{" "}
            <strong>“Paid”</strong> amount above goes up, your payment has been recorded.
          </li>
        </ol>
      )}
      <dl className={s.bank}>
        <div>
          <dt>{t("Банк", "Bank")}</dt>
          <dd>{trMsg(lang, bank.bank)}</dd>
        </div>
        <div>
          <dt>{t("Дансны дугаар", "Account number")}</dt>
          <dd>{bank.account_number ? <CopyCode code={bank.account_number} /> : t("Тун удахгүй", "Coming soon")}</dd>
        </div>
        {bank.iban && (
          <div>
            <dt>{t("IBAN (гадаад болон зарим банкнаас шилжүүлэхэд)", "IBAN (for transfers from abroad and some banks)")}</dt>
            <dd><CopyCode code={bank.iban} /></dd>
          </div>
        )}
        {bank.account_holder && (
          <div>
            <dt>{t("Хүлээн авагч", "Recipient")}</dt>
            <dd>{bank.account_holder}</dd>
          </div>
        )}
      </dl>
    </section>
  );
}
