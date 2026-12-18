"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { ApiError, errorText, type ApiErrors } from "@/lib/api";
import { useAuth, type AuthMode, type ResetChannel } from "@/lib/auth";
import { useLang } from "@/lib/lang";
import Field, { FormError } from "./Field";
import styles from "./AuthModal.module.css";

const CLOSE_MS = 220;

export default function AuthModal() {
  const { modal, openAuth, closeAuth } = useAuth();
  const { t } = useLang();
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
                    {m === "login" ? t("Нэвтрэх", "Log in") : t("Бүртгүүлэх", "Sign up")}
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
  const { t } = useLang();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const { errors, busy, run, general } = useSubmit();

  const submit = (e: FormEvent) => {
    e.preventDefault();
    run(() => login(identifier, password));
  };

  return (
    <form className={styles.form} onSubmit={submit} noValidate>
      <h2 id="auth-title">{t("Нэвтрэх", "Log in")}</h2>
      <p className={styles.hint}>
        {t("Cosplay X-Mas сайтын бүртгэлтэй бол түүгээрээ нэвтэрнэ.", "If you have a Cosplay X-Mas account, log in with it.")}
      </p>
      <Field label={t("Имэйл эсвэл утасны дугаар", "Email or phone number")} error={errorText(errors.identifier)}>
        <input value={identifier} onChange={(e) => setIdentifier(e.target.value)} autoComplete="username" autoFocus />
      </Field>
      <Field label={t("Нууц үг", "Password")} error={errorText(errors.password)}>
        <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" />
      </Field>
      <p className={styles.forgot}>
        <button type="button" onClick={() => openAuth("reset")}>
          {t("Нууц үгээ мартсан уу?", "Forgot your password?")}
        </button>
      </p>
      <FormError>{general}</FormError>
      <button type="submit" className="btn btn-primary" disabled={busy}>
        {busy ? t("Түр хүлээнэ үү...", "Please wait...") : t("Нэвтрэх", "Log in")}
      </button>
      <p className={styles.switch}>
        {t("Бүртгэлгүй юу?", "No account yet?")}{" "}
        <button type="button" onClick={() => openAuth("register")}>
          {t("Бүртгүүлэх", "Sign up")}
        </button>
      </p>
    </form>
  );
}

function RegisterForm() {
  const { startRegister, resendRegisterCode, verifyRegister, openAuth } = useAuth();
  const { t } = useLang();
  const [form, setForm] = useState({ full_name: "", email: "", phone: "", password: "", password2: "" });
  const [pending, setPending] = useState<{ token: string; email: string; phone: string; ttl: number } | null>(null);
  const [code, setCode] = useState("");
  const [resent, setResent] = useState(false);
  const { errors, setErrors, busy, run, general } = useSubmit();
  const emailTimer = useCountdown();
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: e.target.value });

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
    });
  };

  const resend = () =>
    pending &&
    run(async () => {
      setResent(false);
      const res = await resendRegisterCode(pending.token);
      emailTimer.start(res.resend_in);
      setResent(true);
    });

  const verify = (e: FormEvent) => {
    e.preventDefault();
    if (!pending) return;
    run(async () => {
      try {
        await verifyRegister(pending.token, code);
      } catch (err) {
        // Хугацаа дууссан / олон удаа буруу бол эхний алхам руу буцна (бөглөсөн мэдээлэл хадгалагдана).
        if (err instanceof ApiError && !err.errors.email_code && /Дахин бүртгүүлнэ/.test(String(err.errors.detail))) {
          setPending(null);
          setCode("");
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
        <h2 id="auth-title">{t("Баталгаажуулах", "Verification")}</h2>
        <p className={styles.hint}>
          {t("", "We sent a 6-digit code to ")}
          <strong>{pending.email}</strong>
          {t(
            ` имэйл рүү 6 оронтой код илгээлээ. Код ${pending.ttl} минут хүчинтэй. Ирэхгүй бол Spam хавтсаа шалгана уу.`,
            `. The code is valid for ${pending.ttl} minutes. If it doesn't arrive, check your spam folder.`,
          )}
        </p>
        <Field label={t("Имэйлд ирсэн код", "Code from the email")} error={errorText(errors.email_code)}>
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
        <button type="button" className={styles.resend} onClick={resend} disabled={busy || emailTimer.left > 0}>
          {t("Имэйл рүү дахин илгээх", "Resend to email")}
          {emailTimer.left > 0 && ` (${emailTimer.left}${t("с", "s")})`}
        </button>
        {resent && <p className={styles.hint}>{t("Имэйл рүү шинэ код илгээлээ.", "We sent a new code to your email.")}</p>}
        {left !== null && left > 0 && <p className={styles.hint}>{t(`Дахин ${left} удаа оролдох боломжтой.`, `Attempts left: ${left}.`)}</p>}
        <FormError>{general}</FormError>
        <button type="submit" className="btn btn-primary" disabled={busy || code.length !== 6}>
          {busy ? t("Түр хүлээнэ үү...", "Please wait...") : t("Бүртгэл үүсгэх", "Create account")}
        </button>
        <p className={styles.switch}>
          <button type="button" onClick={() => { setPending(null); setErrors({}); setResent(false); }}>
            {t("← Мэдээллээ засах", "← Edit your details")}
          </button>
        </p>
      </form>
    );
  }

  return (
    <form className={styles.form} onSubmit={submit} noValidate>
      <h2 id="auth-title">{t("Бүртгэл үүсгэх", "Create an account")}</h2>
      <Field label={t("Нэр", "Name")} error={errorText(errors.full_name)}>
        <input value={form.full_name} onChange={set("full_name")} autoComplete="name" autoFocus />
      </Field>
      <Field label={t("Имэйл", "Email")} error={errorText(errors.email)}>
        <input type="email" value={form.email} onChange={set("email")} autoComplete="email" />
      </Field>
      <Field label={t("Утасны дугаар", "Phone number")} error={errorText(errors.phone)}>
        <input type="tel" inputMode="numeric" value={form.phone} onChange={set("phone")} placeholder="99112233" autoComplete="tel" />
      </Field>
      <Field label={t("Нууц үг", "Password")} error={errorText(errors.password)}>
        <input type="password" value={form.password} onChange={set("password")} autoComplete="new-password" />
      </Field>
      <Field label={t("Нууц үг давтах", "Repeat password")} error={errorText(errors.password2)}>
        <input type="password" value={form.password2} onChange={set("password2")} autoComplete="new-password" />
      </Field>
      <p className={styles.hint}>
        {t("Имэйлээ баталгаажуулахын тулд нэг удаагийн код илгээнэ.", "We will send a one-time code to verify your email.")}
      </p>
      <p className={styles.hint}>
        {t("Бүртгүүлснээр та", "By signing up, you agree to the")}{" "}
        <a href="/xmas2026/terms" target="_blank">
          {t("Үйлчилгээний нөхцөл", "Terms of service")}
        </a>{" "}
        {t("болон", "and the")}{" "}
        <a href="/xmas2026/privacy" target="_blank">
          {t("Нууцлалын бодлого", "Privacy policy")}
        </a>
        {t("-г зөвшөөрнө.", ".")}
      </p>
      <FormError>{general}</FormError>
      <button type="submit" className="btn btn-primary" disabled={busy}>
        {busy ? t("Түр хүлээнэ үү...", "Please wait...") : t("Үргэлжлүүлэх", "Continue")}
      </button>
      <p className={styles.switch}>
        {t("Бүртгэлтэй юу?", "Already have an account?")}{" "}
        <button type="button" onClick={() => openAuth("login")}>
          {t("Нэвтрэх", "Log in")}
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
  const { t } = useLang();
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
        <h2 id="auth-title">{t("Нууц үг солигдлоо", "Password changed")}</h2>
        <p className={styles.hint}>
          {t(
            "Шинэ нууц үгээрээ нэвтэрлээ. Бусад төхөөрөмж дээрх нэвтрэлт хүчингүй боллоо.",
            "You are logged in with your new password. All other devices have been logged out.",
          )}
        </p>
        <button type="button" className="btn btn-primary" onClick={closeAuth}>
          {t("Хаах", "Close")}
        </button>
      </div>
    );
  }

  if (step === "confirm") {
    const where = channel === "email" ? t("имэйл", "email") : t("утас", "phone");
    return (
      <form className={styles.form} onSubmit={submitConfirm} noValidate>
        <h2 id="auth-title">{t("Код оруулах", "Enter the code")}</h2>
        <p className={styles.hint}>
          {t("", "If ")}
          <strong>{identifier}</strong>
          {t(
            ` бүртгэлтэй бол таны ${where} руу 6 оронтой код илгээлээ. Код ${ttlMinutes} минут хүчинтэй.`,
            ` is registered, we sent a 6-digit code to your ${where}. The code is valid for ${ttlMinutes} minutes.`,
          )}
        </p>
        <Field label={t("Баталгаажуулах код", "Verification code")} error={errorText(errors.code)}>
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
        <Field label={t("Шинэ нууц үг", "New password")} error={errorText(errors.password)}>
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="new-password" />
        </Field>
        <Field label={t("Шинэ нууц үг давтах", "Repeat new password")} error={errorText(errors.password2)}>
          <input type="password" value={password2} onChange={(e) => setPassword2(e.target.value)} autoComplete="new-password" />
        </Field>
        <FormError>{general ?? errorText(errors.identifier)}</FormError>
        <button type="submit" className="btn btn-primary" disabled={busy || code.length !== 6}>
          {busy ? t("Түр хүлээнэ үү...", "Please wait...") : t("Нууц үг солих", "Change password")}
        </button>
        <p className={styles.switch}>
          {t("Код ирсэнгүй юу?", "Didn't get the code?")}{" "}
          <button type="button" onClick={send} disabled={busy || timer.left > 0}>
            {t("Дахин илгээх", "Resend")}
            {timer.left > 0 && ` (${timer.left}${t("с", "s")})`}
          </button>
        </p>
        <p className={styles.switch}>
          <button type="button" onClick={() => { setStep("request"); setCode(""); setErrors({}); }}>
            {user
              ? t("Өөр сувгаар авах", "Get the code another way")
              : t("Өөр имэйл / дугаар оруулах", "Use a different email / number")}
          </button>
        </p>
      </form>
    );
  }

  return (
    <form className={styles.form} onSubmit={submitRequest} noValidate>
      <h2 id="auth-title">{user ? t("Нууц үг солих", "Change password") : t("Нууц үг сэргээх", "Reset password")}</h2>
      {user ? (
        <>
          <p className={styles.hint}>{t("Баталгаажуулах кодыг хаана авах вэ?", "Where should we send the verification code?")}</p>
          <div className={styles.channels} role="radiogroup" aria-label={t("Код авах суваг", "Code delivery method")}>
            {[
              { value: user.email, label: t("Имэйлээр", "By email") },
              { value: user.phone, label: t("Утсаар (SMS)", "By phone (SMS)") },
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
          <p className={styles.hint}>
            {t(
              "Бүртгэлтэй имэйл эсвэл утасны дугаараа оруулна уу. Тэр рүү 6 оронтой код илгээнэ.",
              "Enter the email or phone number of your account. We will send a 6-digit code to it.",
            )}
          </p>
          <Field label={t("Имэйл эсвэл утасны дугаар", "Email or phone number")} error={errorText(errors.identifier)}>
            <input value={identifier} onChange={(e) => setIdentifier(e.target.value)} autoComplete="username" autoFocus />
          </Field>
        </>
      )}
      <FormError>{general}</FormError>
      <button type="submit" className="btn btn-primary" disabled={busy || !identifier.trim()}>
        {busy ? t("Түр хүлээнэ үү...", "Please wait...") : t("Код авах", "Get code")}
      </button>
      {!user && (
        <p className={styles.switch}>
          <button type="button" onClick={() => openAuth("login")}>
            {t("Нэвтрэх рүү буцах", "Back to login")}
          </button>
        </p>
      )}
    </form>
  );
}
