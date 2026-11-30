"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { ApiError, errorText, type ApiErrors } from "@/lib/api";
import { useAuth, type AuthMode, type ResetChannel } from "@/lib/auth";
import Field, { FormError } from "../ui/Field";
import styles from "./AuthModal.module.css";

const CLOSE_MS = 220;

export default function AuthModal() {
  const { modal, openAuth, closeAuth } = useAuth();
  const ref = useRef<HTMLDialogElement>(null);
  const [closing, setClosing] = useState(false);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (modal && !dialog.open) dialog.showModal();
    if (!modal && dialog.open) dialog.close();
  }, [modal]);

  /** Гарах animation дуусахыг хүлээгээд хаана. */
  const requestClose = () => {
    if (closing) return;
    setClosing(true);
    setTimeout(() => {
      setClosing(false);
      closeAuth();
    }, CLOSE_MS);
  };

  return (
    <dialog
      ref={ref}
      className={styles.dialog}
      data-closing={closing ? "" : undefined}
      onCancel={(e) => {
        e.preventDefault(); // Esc дарахад ч animation-тай хаана
        requestClose();
      }}
      onClose={closeAuth}
      onClick={(e) => e.target === ref.current && requestClose()}
      aria-labelledby="auth-title"
    >
      {modal && (
        <div className={styles.panel}>
          {modal === "reset" ? (
            <ResetForm key="reset" />
          ) : (
            <>
              <div className={styles.tabs} role="tablist">
                {(["login", "register"] as AuthMode[]).map((m) => (
                  <button
                    key={m}
                    type="button"
                    role="tab"
                    aria-selected={modal === m}
                    className={modal === m ? styles.tabActive : ""}
                    onClick={() => openAuth(m)}
                  >
                    {m === "login" ? "Нэвтрэх" : "Бүртгүүлэх"}
                  </button>
                ))}
              </div>
              {modal === "login" ? <LoginForm key="login" /> : <RegisterForm key="register" />}
            </>
          )}
        </div>
      )}
    </dialog>
  );
}

function useSubmit() {
  const [errors, setErrors] = useState<ApiErrors>({});
  const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    setErrors({});
    try {
      await fn();
    } catch (e) {
      if (e instanceof ApiError && e.status === 429) {
        // Серверийн монгол тайлбар (түгжээ, хэт олон код) байвал түүнийг, үгүй бол ерөнхий мессеж.
        const detail = errorText(e.errors.detail);
        setErrors({
          detail: detail && /[А-Яа-яӨөҮү]/.test(detail) ? detail : "Хэт олон оролдлого хийлээ. Түр хүлээгээд дахин оролдоно уу.",
        });
      } else {
        setErrors(e instanceof ApiError ? e.errors : { detail: "Алдаа гарлаа." });
      }
    } finally {
      setBusy(false);
    }
  };
  const general = errorText(errors.non_field_errors) ?? errorText(errors.detail);
  return { errors, setErrors, busy, run, general };
}

function LoginForm() {
  const { login, openAuth } = useAuth();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const { errors, busy, run, general } = useSubmit();

  const submit = (e: FormEvent) => {
    e.preventDefault();
    run(() => login(identifier, password));
  };

  return (
    <form className={styles.form} onSubmit={submit} noValidate>
      <h2 id="auth-title">Тавтай морил!</h2>
      <Field label="Имэйл эсвэл утасны дугаар" error={errorText(errors.identifier)}>
        <input value={identifier} onChange={(e) => setIdentifier(e.target.value)} autoComplete="username" autoFocus />
      </Field>
      <Field label="Нууц үг" error={errorText(errors.password)}>
        <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" />
      </Field>
      <p className={styles.forgot}>
        <button type="button" onClick={() => openAuth("reset")}>
          Нууц үгээ мартсан уу?
        </button>
      </p>
      <FormError>{general}</FormError>
      <button type="submit" className="btn btn-primary" disabled={busy}>
        {busy ? "Түр хүлээнэ үү..." : "Нэвтрэх"}
      </button>
      <p className={styles.switch}>
        Бүртгэлгүй юу?{" "}
        <button type="button" onClick={() => openAuth("register")}>
          Бүртгүүлэх
        </button>
      </p>
    </form>
  );
}

function RegisterForm() {
  const { startRegister, resendRegisterCode, verifyRegister, openAuth } = useAuth();
  const [form, setForm] = useState({ full_name: "", email: "", phone: "", password: "", password2: "" });
  const [pending, setPending] = useState<{ token: string; email: string; phone: string; ttl: number } | null>(null);
  const [codes, setCodes] = useState({ email: "", phone: "" });
  const [notice, setNotice] = useState("");
  const { errors, setErrors, busy, run, general } = useSubmit();
  const emailTimer = useCountdown();
  const phoneTimer = useCountdown();
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: e.target.value });
  const setCode = (k: "email" | "phone") => (e: React.ChangeEvent<HTMLInputElement>) =>
    setCodes({ ...codes, [k]: e.target.value.replace(/\D/g, "").slice(0, 6) });

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (form.password !== form.password2) {
      setErrors({ password2: "Нууц үг таарахгүй байна." });
      return;
    }
    const { password2: _, ...input } = form;
    void _;
    run(async () => {
      const res = await startRegister(input);
      setPending({ token: res.token, email: res.email, phone: res.phone, ttl: Math.round(res.expires_in / 60) });
      emailTimer.start(res.resend_in);
      phoneTimer.start(res.resend_in);
    });
  };

  const resend = (channel: "email" | "phone") =>
    pending &&
    run(async () => {
      setNotice("");
      const res = await resendRegisterCode(pending.token, channel);
      (channel === "email" ? emailTimer : phoneTimer).start(res.resend_in);
      setNotice(channel === "email" ? "Имэйл рүү шинэ код илгээлээ." : "Утас руу шинэ код илгээлээ.");
    });

  const verify = (e: FormEvent) => {
    e.preventDefault();
    if (!pending) return;
    run(async () => {
      try {
        await verifyRegister(pending.token, codes.email, codes.phone);
      } catch (err) {
        // Хугацаа дууссан / олон удаа буруу бол эхний алхам руу буцна (бөглөсөн мэдээлэл хадгалагдана).
        if (err instanceof ApiError && !err.errors.email_code && !err.errors.phone_code && /Дахин бүртгүүлнэ/.test(String(err.errors.detail))) {
          setPending(null);
          setCodes({ email: "", phone: "" });
        }
        throw err;
      }
    });
  };

  if (pending) {
    // DRF талбарын утгыг текст болгож буцаадаг ("3").
    const leftText = errorText(errors.attempts_left);
    const left = leftText ? Number(leftText) : null;
    return (
      <form className={styles.form} onSubmit={verify} noValidate>
        <h2 id="auth-title">Баталгаажуулах</h2>
        <p className={styles.hint}>
          <strong>{pending.email}</strong> имэйл болон <strong>{pending.phone}</strong> дугаар руу тус бүр 6 оронтой код
          илгээлээ. Код {pending.ttl} минут хүчинтэй.
        </p>
        <Field label="Имэйлд ирсэн код" error={errorText(errors.email_code)}>
          <input
            className={styles.code}
            value={codes.email}
            onChange={setCode("email")}
            inputMode="numeric"
            placeholder="••••••"
            maxLength={6}
            autoFocus
          />
        </Field>
        <button type="button" className={styles.resend} onClick={() => resend("email")} disabled={busy || emailTimer.left > 0}>
          {emailTimer.left > 0 ? `Имэйл рүү дахин илгээх (${emailTimer.left}с)` : "Имэйл рүү дахин илгээх"}
        </button>
        <Field label="Утсанд (SMS) ирсэн код" error={errorText(errors.phone_code)}>
          <input
            className={styles.code}
            value={codes.phone}
            onChange={setCode("phone")}
            inputMode="numeric"
            autoComplete="one-time-code"
            placeholder="••••••"
            maxLength={6}
          />
        </Field>
        <button type="button" className={styles.resend} onClick={() => resend("phone")} disabled={busy || phoneTimer.left > 0}>
          {phoneTimer.left > 0 ? `Утас руу дахин илгээх (${phoneTimer.left}с)` : "Утас руу дахин илгээх"}
        </button>
        {notice && <p className={styles.hint}>{notice}</p>}
        {left !== null && left > 0 && <p className={styles.hint}>Дахин {left} удаа оролдох боломжтой.</p>}
        <FormError>{general}</FormError>
        <button type="submit" className="btn btn-primary" disabled={busy || codes.email.length !== 6 || codes.phone.length !== 6}>
          {busy ? "Түр хүлээнэ үү..." : "Бүртгэл үүсгэх"}
        </button>
        <p className={styles.switch}>
          <button type="button" onClick={() => { setPending(null); setErrors({}); setNotice(""); }}>
            ← Мэдээллээ засах
          </button>
        </p>
      </form>
    );
  }

  return (
    <form className={styles.form} onSubmit={submit} noValidate>
      <h2 id="auth-title">Бүртгэл үүсгэх</h2>
      <Field label="Нэр" error={errorText(errors.full_name)}>
        <input value={form.full_name} onChange={set("full_name")} autoComplete="name" autoFocus />
      </Field>
      <Field label="Имэйл" error={errorText(errors.email)}>
        <input type="email" value={form.email} onChange={set("email")} autoComplete="email" />
      </Field>
      <Field label="Утасны дугаар" error={errorText(errors.phone)}>
        <input type="tel" inputMode="numeric" value={form.phone} onChange={set("phone")} placeholder="99112233" autoComplete="tel" />
      </Field>
      <Field label="Нууц үг" error={errorText(errors.password)}>
        <input type="password" value={form.password} onChange={set("password")} autoComplete="new-password" />
      </Field>
      <Field label="Нууц үг давтах" error={errorText(errors.password2)}>
        <input type="password" value={form.password2} onChange={set("password2")} autoComplete="new-password" />
      </Field>
      <p className={styles.hint}>Имэйл болон утсаа баталгаажуулахын тулд тус бүр рүү нэг удаагийн код илгээнэ.</p>
      <p className={styles.hint}>
        Бүртгүүлснээр та{" "}
        <Link href="/terms" target="_blank">
          Үйлчилгээний нөхцөл
        </Link>{" "}
        болон{" "}
        <Link href="/privacy" target="_blank">
          Нууцлалын бодлого
        </Link>
        -г зөвшөөрнө.
      </p>
      <FormError>{general}</FormError>
      <button type="submit" className="btn btn-primary" disabled={busy}>
        {busy ? "Түр хүлээнэ үү..." : "Үргэлжлүүлэх"}
      </button>
      <p className={styles.switch}>
        Бүртгэлтэй юу?{" "}
        <button type="button" onClick={() => openAuth("login")}>
          Нэвтрэх
        </button>
      </p>
    </form>
  );
}

/** Дахин код авах хүртэл үлдсэн секунд. */
function useCountdown() {
  const [until, setUntil] = useState(0);
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (until <= now) return;
    const t = setTimeout(() => setNow(Date.now()), 1000);
    return () => clearTimeout(t);
  }, [until, now]);
  return {
    left: Math.max(0, Math.ceil((until - now) / 1000)),
    start: (seconds: number) => {
      const t = Date.now();
      setNow(t);
      setUntil(t + seconds * 1000);
    },
  };
}

/** Нууц үг сэргээх / солих: имэйл эсвэл утас руу 6 оронтой код илгээж, шинэ нууц үг тавина. */
function ResetForm() {
  const { user, requestPasswordReset, confirmPasswordReset, openAuth, closeAuth } = useAuth();
  const [step, setStep] = useState<"request" | "confirm" | "done">("request");
  const [identifier, setIdentifier] = useState(user?.email ?? "");
  const [channel, setChannel] = useState<ResetChannel>("email");
  const [ttlMinutes, setTtlMinutes] = useState(10);
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [password2, setPassword2] = useState("");
  const { errors, setErrors, busy, run, general } = useSubmit();
  const timer = useCountdown();

  const send = () =>
    run(async () => {
      const res = await requestPasswordReset(identifier);
      setChannel(res.channel);
      setTtlMinutes(Math.round(res.expires_in / 60));
      timer.start(res.resend_in);
      setStep("confirm");
    });

  const submitRequest = (e: FormEvent) => {
    e.preventDefault();
    send();
  };

  const submitConfirm = (e: FormEvent) => {
    e.preventDefault();
    if (password !== password2) {
      setErrors({ password2: "Нууц үг таарахгүй байна." });
      return;
    }
    run(async () => {
      await confirmPasswordReset(identifier, code, password);
      setStep("done");
    });
  };

  if (step === "done") {
    return (
      <div className={styles.form}>
        <h2 id="auth-title">Нууц үг солигдлоо</h2>
        <p className={styles.hint}>Шинэ нууц үгээрээ нэвтэрлээ. Бусад төхөөрөмж дээрх нэвтрэлт хүчингүй боллоо.</p>
        <button type="button" className="btn btn-primary" onClick={closeAuth}>
          Хаах
        </button>
      </div>
    );
  }

  if (step === "confirm") {
    const where = channel === "email" ? "имэйл" : "утас";
    return (
      <form className={styles.form} onSubmit={submitConfirm} noValidate>
        <h2 id="auth-title">Код оруулах</h2>
        <p className={styles.hint}>
          <strong>{identifier}</strong> бүртгэлтэй бол таны {where} руу 6 оронтой код илгээлээ. Код {ttlMinutes} минут хүчинтэй.
        </p>
        <Field label="Баталгаажуулах код" error={errorText(errors.code)}>
          <input
            className={styles.code}
            value={code}
            onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
            inputMode="numeric"
            autoComplete="one-time-code"
            placeholder="••••••"
            maxLength={6}
            autoFocus
          />
        </Field>
        <Field label="Шинэ нууц үг" error={errorText(errors.password)}>
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="new-password" />
        </Field>
        <Field label="Шинэ нууц үг давтах" error={errorText(errors.password2)}>
          <input type="password" value={password2} onChange={(e) => setPassword2(e.target.value)} autoComplete="new-password" />
        </Field>
        <FormError>{general ?? errorText(errors.identifier)}</FormError>
        <button type="submit" className="btn btn-primary" disabled={busy || code.length !== 6}>
          {busy ? "Түр хүлээнэ үү..." : "Нууц үг солих"}
        </button>
        <p className={styles.switch}>
          Код ирсэнгүй юу?{" "}
          <button type="button" onClick={send} disabled={busy || timer.left > 0}>
            {timer.left > 0 ? `Дахин илгээх (${timer.left}с)` : "Дахин илгээх"}
          </button>
        </p>
        <p className={styles.switch}>
          <button type="button" onClick={() => { setStep("request"); setCode(""); setErrors({}); }}>
            {user ? "Өөр сувгаар авах" : "Өөр имэйл / дугаар оруулах"}
          </button>
        </p>
      </form>
    );
  }

  return (
    <form className={styles.form} onSubmit={submitRequest} noValidate>
      <h2 id="auth-title">{user ? "Нууц үг солих" : "Нууц үг сэргээх"}</h2>
      {user ? (
        <>
          <p className={styles.hint}>Баталгаажуулах кодыг хаана авах вэ?</p>
          <div className={styles.channels} role="radiogroup" aria-label="Код авах суваг">
            {[
              { value: user.email, label: "Имэйлээр" },
              { value: user.phone, label: "Утсаар (SMS)" },
            ].map((c) => (
              <button
                key={c.value}
                type="button"
                role="radio"
                aria-checked={identifier === c.value}
                className={identifier === c.value ? styles.channelActive : ""}
                onClick={() => setIdentifier(c.value)}
              >
                <span>{c.label}</span>
                <small>{c.value}</small>
              </button>
            ))}
          </div>
        </>
      ) : (
        <>
          <p className={styles.hint}>Бүртгэлтэй имэйл эсвэл утасны дугаараа оруулна уу. Тэр рүү 6 оронтой код илгээнэ.</p>
          <Field label="Имэйл эсвэл утасны дугаар" error={errorText(errors.identifier)}>
            <input value={identifier} onChange={(e) => setIdentifier(e.target.value)} autoComplete="username" autoFocus />
          </Field>
        </>
      )}
      <FormError>{general}</FormError>
      <button type="submit" className="btn btn-primary" disabled={busy || !identifier.trim()}>
        {busy ? "Түр хүлээнэ үү..." : "Код авах"}
      </button>
      {!user && (
        <p className={styles.switch}>
          <button type="button" onClick={() => openAuth("login")}>
            Нэвтрэх рүү буцах
          </button>
        </p>
      )}
    </form>
  );
}
