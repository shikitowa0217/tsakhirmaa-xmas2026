"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { ApiError, errorText, type ContestRegistration, type SharedRegistration, type UploadProgress } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { downloadMaterial } from "@/lib/download";
import { dateTime, money } from "@/lib/format";
import { useLang } from "@/lib/lang";
import { checkFile, fileMB, slotHint, slotIcon, slotName, slotsLabel } from "@/lib/materials";
import { trMsg } from "@/lib/messages";
import CopyCode from "../ui/CopyCode";
import { FormError } from "../ui/Field";
import styles from "./Contest.module.css";
import d from "./RegistrationDetail.module.css";
import { useMyRegistration } from "./useContest";

export default function RegistrationDetail({ slug }: { slug: string }) {
  const { user, ready, openAuth } = useAuth();
  const { lang, t } = useLang();
  const { registration: reg, cancelled, setRegistration, loaded } = useMyRegistration(slug);

  if (!ready || (user && !loaded)) return <div className={styles.card}>{t("Ачаалж байна...", "Loading...")}</div>;
  if (!user) {
    return (
      <div className={styles.card}>
        <p>{t("Бүртгэлээ харахын тулд нэвтэрнэ үү.", "Please log in to see your registration.")}</p>
        <button type="button" className="btn btn-primary" onClick={() => openAuth("login")} style={{ alignSelf: "flex-start" }}>
          {t("Нэвтрэх", "Log in")}
        </button>
      </div>
    );
  }
  if (!reg) {
    return (
      <div className={styles.card}>
        <p>
          {cancelled
            ? t(
                `«${cancelled.team_name}» багийн бүртгэл цуцлагдсан байна.`,
                `The registration of team «${cancelled.team_name}» has been cancelled.`,
              )
            : t("Та энэ тэмцээнд бүртгүүлээгүй байна.", "You have not registered for this contest.")}
        </p>
        <Link href={`/contest/${slug}`} className="btn btn-ghost" style={{ alignSelf: "flex-start" }}>
          {t("← Тэмцээний хуудас", "← Contest page")}
        </Link>
      </div>
    );
  }

  return (
    <>
      <div className={styles.card}>
        <Link href={`/contest/${slug}`} className={d.back}>
          ← {t(reg.contest, reg.contest_en)}
        </Link>
        <div className={styles.statusHead}>
          <div>
            <span className={styles.eyebrow}>{t("Миний бүртгэл", "My registration")}</span>
            <h1>«{reg.team_name}»</h1>
            <p className={styles.muted}>
              {reg.members.length} {t("гишүүн", "members")} · {t("Үзүүлбэр", "Performance")}{" "}
              {trMsg(lang, reg.performance_label)} · {t("Холбоо барих", "Contact")} {reg.contact_phone}
            </p>
          </div>
          <span className={`${d.badge} ${reg.status === "paid" ? d.good : d.warning}`}>{trMsg(lang, reg.status_label)}</span>
        </div>
        {reg.can_edit && (
          <Link href={`/contest/${slug}/registration/edit`} className="btn btn-ghost" style={{ alignSelf: "flex-start" }}>
            {t("Мэдээлэл засах", "Edit details")}
          </Link>
        )}
      </div>

      <ShareLink slug={slug} token={reg.share_token} />
      <Payment reg={reg} />
      <Materials reg={reg} onUpdated={setRegistration} />
    </>
  );
}

/** Багийн гишүүдэд илгээх холбоос — нээсэн хүн нэвтрэхгүйгээр бүртгэл, төлбөрийн мэдээллийг харна. */
function ShareLink({ slug, token }: { slug: string; token: string }) {
  const { t } = useLang();
  const [copied, setCopied] = useState(false);
  const [canShare] = useState(() => typeof navigator !== "undefined" && typeof navigator.share === "function");
  const url = typeof window === "undefined" ? "" : `${window.location.origin}/xmas2026/contest/${slug}/team?t=${token}`;

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      /* хуулах эрхгүй бол хэрэглэгч гараар хуулна */
    }
  };

  return (
    <section className={styles.card} aria-labelledby="share-title">
      <h2 id="share-title" className={styles.h2}>
        {t("Багийн холбоос", "Team link")}
      </h2>
      <p className={styles.muted}>
        {t(
          "Энэ холбоосыг багийн гишүүддээ илгээгээрэй. Нээсэн хүн нэвтрэхгүйгээр багийн бүртгэл, төлбөрийн мэдээлэл, кодыг харж хураамжаа шилжүүлж болно.",
          "Send this link to your team members. Anyone who opens it can see the team's registration, payment details and code without logging in, and can transfer their fee.",
        )}
      </p>
      <p className={d.alert} role="note">
        <strong>{t("Анхаар:", "Important:")}</strong>{" "}
        {t(
          "Холбоосыг зөвхөн багийнхаа гишүүдэд өгнө үү. Холбоостой хэн ч танай багийн гишүүдийн нэр, төлбөрийн мэдээллийг харж чадна. Тиймээс нийтийн group, сошиал хуудсанд бүү тавиарай.",
          "Share this link only with your team members. Anyone with the link can see your members' names and payment details, so do not post it in public groups or on social media.",
        )}
      </p>
      <div className={d.share}>
        <input readOnly value={url} aria-label={t("Багийн холбоос", "Team link")} onFocus={(e) => e.currentTarget.select()} />
        <button type="button" className="btn btn-primary" onClick={copy}>
          {copied ? t("Хуулагдлаа ✓", "Copied ✓") : t("Хуулах", "Copy")}
        </button>
        {canShare && (
          <button
            type="button"
            className="btn btn-ghost"
            onClick={() => navigator.share({ title: t("Багийн косплей тэмцээний бүртгэл", "Team cosplay contest registration"), url }).catch(() => {})}
          >
            {t("Илгээх", "Share")}
          </button>
        )}
      </div>
    </section>
  );
}

export function Payment({ reg }: { reg: ContestRegistration | SharedRegistration }) {
  const { lang, t } = useLang();
  const percent = reg.amount_due ? Math.min(100, (reg.paid_amount / reg.amount_due) * 100) : 100;

  return (
    <section className={styles.card} aria-labelledby="pay-title">
      <h2 id="pay-title" className={styles.h2}>
        {t("Оролцогчийн хураамж", "Participation fee")}
      </h2>

      <div className={d.summary}>
        <div>
          <span>{t("Нийт", "Total")}</span>
          <strong>{money(reg.amount_due)}</strong>
          <small>
            {money(reg.fee_per_member)} × {reg.members.length} {t("гишүүн", "members")}
          </small>
        </div>
        <div>
          <span>{t("Төлсөн", "Paid")}</span>
          <strong>{money(reg.paid_amount)}</strong>
          <small>
            {t(
              `${reg.covered_members}/${reg.members.length} гишүүний хураамж`,
              `Fees for ${reg.covered_members} of ${reg.members.length} members`,
            )}
          </small>
        </div>
        <div>
          <span>{t("Үлдэгдэл", "Remaining")}</span>
          <strong className={reg.remaining_amount > 0 ? d.due : ""}>{money(reg.remaining_amount)}</strong>
        </div>
      </div>
      <div className={d.progress} role="progressbar" aria-valuenow={Math.round(percent)} aria-valuemin={0} aria-valuemax={100}>
        <span style={{ width: `${percent}%` }} />
      </div>

      {reg.status !== "paid" && reg.amount_due > 0 && (
        <div className={d.howto}>
          <h3 className={styles.h3}>{t("Хураамжаа хэрхэн төлөх вэ?", "How to pay the fee")}</h3>
          <div className={d.teamCode}>
            <span>{t("Танай багийн төлбөрийн код", "Your team's payment code")}</span>
            <CopyCode code={reg.payment_code} large />
          </div>
          <HowToPay reg={reg} />
          <dl className={d.bank}>
            <div>
              <dt>{t("Банк", "Bank")}</dt>
              <dd>{trMsg(lang, reg.bank.bank)}</dd>
            </div>
            <div>
              <dt>{t("Дансны дугаар", "Account number")}</dt>
              <dd>{reg.bank.account_number ? <CopyCode code={reg.bank.account_number} /> : t("Тун удахгүй", "Coming soon")}</dd>
            </div>
            {reg.bank.iban && (
              <div>
                <dt>{t("IBAN (гадаад болон зарим банкнаас шилжүүлэхэд)", "IBAN (for transfers from abroad and some banks)")}</dt>
                <dd>
                  <CopyCode code={reg.bank.iban} />
                </dd>
              </div>
            )}
            {reg.bank.account_holder && (
              <div>
                <dt>{t("Хүлээн авагч", "Recipient")}</dt>
                <dd>{reg.bank.account_holder}</dd>
              </div>
            )}
          </dl>
        </div>
      )}

      <div className={d.tableWrap}>
        <table className={styles.table} style={{ maxWidth: "none" }}>
          <thead>
            <tr>
              <th>#</th>
              <th>{t("Гишүүн", "Member")}</th>
              <th>{t("Дүр", "Character")}</th>
              <th>{t("Фандом", "Fandom")}</th>
            </tr>
          </thead>
          <tbody>
            {reg.members.map((m, i) => (
              <tr key={i}>
                <td className={styles.muted}>{i + 1}</td>
                <td>
                  <strong>{m.name}</strong>
                </td>
                <td>{m.character}</td>
                <td className={styles.muted}>{m.fandom}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function HowToPay({ reg }: { reg: ContestRegistration | SharedRegistration }) {
  const { lang } = useLang();
  if (lang === "mn") {
    return (
      <ol>
        <li>
          Доорх данс руу мөнгөө шилжүүлнэ. Нэг гишүүний хураамж <strong>{money(reg.fee_per_member)}</strong>. Гишүүн бүр
          өөрийнхөө хэсгийг тусдаа төлж болно. Хэд хэдээрээ нийлж, эсвэл нэг хүн бүх үлдэгдлийг (
          <strong>{money(reg.remaining_amount)}</strong>) нэг дор төлж ч болно.
        </li>
        <li>
          Шилжүүлэхдээ <strong>гүйлгээний утга</strong> (тайлбар бичдэг хэсэг) дээр багийн кодоо{" "}
          <strong>{reg.payment_code}</strong> гэж бичнэ. Ингэж бичвэл мөнгө танай багийнх гэдгийг бид мэднэ.
        </li>
        <li>
          Эцэг эх эсвэл өөр хүнээр шилжүүлүүлэх бол энэ кодыг заавал хэлж өгөөрэй.
        </li>
        <li>
          Код бичих боломжгүй бол гүйлгээний утга дээр <strong>утасны дугаараа</strong> бичээрэй. Ажилтан тэр дугаар
          руу залгаж аль багийнх болохыг тодруулна.
        </li>
        <li>
          Мөнгө орсны дараа зохион байгуулагч шалгаж баталгаажуулна. Шалгахад хэсэг хугацаа орж болно. Дээрх{" "}
          <strong>«Төлсөн»</strong> дүн нэмэгдвэл таны төлбөр бүртгэгдсэн гэсэн үг.
        </li>
      </ol>
    );
  }
  return (
    <ol>
      <li>
        Transfer the money to the account below. The fee for one member is <strong>{money(reg.fee_per_member)}</strong>.
        Each member can pay their own share separately, several members can pay together, or one person can pay the whole
        remaining amount (<strong>{money(reg.remaining_amount)}</strong>) at once.
      </li>
      <li>
        Write your team code <strong>{reg.payment_code}</strong> in the <strong>transfer description</strong>. This is
        how we know the payment belongs to your team.
      </li>
      <li>If a parent or someone else makes the transfer for you, be sure to give them this code.</li>
      <li>
        If you cannot write the code, write your <strong>phone number</strong> in the transfer description. Our staff
        will call that number to find out which team the payment is for.
      </li>
      <li>
        Once the money arrives, the organizer checks and confirms it, which may take some time. When the{" "}
        <strong>“Paid”</strong> amount above goes up, your payment has been recorded.
      </li>
    </ol>
  );
}

type Uploading = UploadProgress & { name: string; index: number; count: number };

/** Одоо илгээж буй файлын явц. Бүрэн илгээгдсэний дараа сервер хадгалж дуустал хэдэн секунд хүлээнэ. */
function UploadBar({ upload }: { upload: Uploading }) {
  const { t } = useLang();
  const { name, index, count, loaded, total } = upload;
  const saving = total > 0 && loaded >= total;
  const percent = total ? Math.floor((loaded / total) * 100) : 0;

  return (
    <div className={d.uploading}>
      <div className={d.uploadHead}>
        <span id="upload-name">
          {name}
          {count > 1 && ` (${index}/${count})`}
        </span>
        <strong>{saving ? t("Хадгалж байна...", "Saving...") : `${percent}%`}</strong>
      </div>
      <div
        className={`${d.progress} ${saving ? d.saving : ""}`}
        role="progressbar"
        aria-labelledby="upload-name"
        aria-valuenow={percent}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <span style={{ width: `${percent}%` }} />
      </div>
      <small className={styles.muted}>
        {fileMB(loaded)} / {fileMB(total)}MB · {t("Дуустал энэ хуудсыг бүү хаагаарай.", "Keep this page open until it finishes.")}
      </small>
    </div>
  );
}

function Materials({ reg, onUpdated }: { reg: ContestRegistration; onUpdated: (r: ContestRegistration) => void }) {
  const { authApi, authUpload } = useAuth();
  const { lang, t } = useLang();
  // Хэсэг бүрт сонгосон файл (түлхүүрээр). Input-ийг key солиж цэвэрлэнэ.
  const [picked, setPicked] = useState<Record<string, File>>({});
  const [inputKey, setInputKey] = useState(0);
  const [uploading, setUploading] = useState<Uploading | null>(null);
  const [errors, setErrors] = useState<Record<string, unknown>>({});
  const [done, setDone] = useState(false);
  const [now] = useState(() => Date.now());
  const m = reg.materials;
  const closed = m.deadline ? new Date(m.deadline).getTime() < now : false;
  const uploaded = Object.fromEntries(m.files.map((f) => [f.key, f]));

  const pick = (key: string, file: File | undefined) => {
    const next = { ...picked };
    if (file) next[key] = file;
    else delete next[key];
    setPicked(next);
    const slot = m.slots.find((s) => s.key === key);
    const err = slot && file ? checkFile(slot, file) : null;
    setErrors((prev) => ({ ...prev, [key]: err ?? undefined, detail: undefined }));
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const chosen = m.slots.filter((s) => picked[s.key]);
    if (!chosen.length) {
      setErrors({ detail: "Илгээх файлаа сонгоно уу." });
      return;
    }
    // Илгээхээс өмнө төрөл, хэмжээг шууд шалгана.
    const invalid = Object.fromEntries(
      chosen.map((s) => [s.key, checkFile(s, picked[s.key])]).filter(([, err]) => err),
    );
    if (Object.keys(invalid).length) {
      setErrors(invalid);
      return;
    }
    setErrors({});
    setDone(false);
    // Файл бүрийг тусдаа хүсэлтээр — нэг хүсэлт серверийн 510MB хязгаарт багтана.
    const left = { ...picked };
    try {
      for (const [i, slot] of chosen.entries()) {
        const file = picked[slot.key];
        const current = { name: slotName(slot, lang), index: i + 1, count: chosen.length };
        setUploading({ ...current, loaded: 0, total: file.size });
        const body = new FormData();
        body.append(slot.key, file);
        onUpdated(
          await authUpload<ContestRegistration>(`/contest/registrations/${reg.id}/materials/`, body, (p) =>
            setUploading({ ...current, ...p }),
          ),
        );
        delete left[slot.key];
      }
      setDone(true);
    } catch (err) {
      setErrors(err instanceof ApiError ? err.errors : { detail: "Алдаа гарлаа." });
    } finally {
      // Амжилттай илгээгдсэнийг жагсаалтаас хасна; алдаатай нь сонгогдсон хэвээр.
      setPicked(left);
      if (!Object.keys(left).length) setInputKey((k) => k + 1);
      setUploading(null);
    }
  };

  const download = async (kind: string) => {
    try {
      await downloadMaterial(authApi, reg.id, kind);
    } catch {
      setErrors({ detail: "Файл татаж чадсангүй." });
    }
  };

  const tone = m.status === "approved" ? d.good : m.status === "rejected" ? d.serious : m.status === "submitted" ? d.info : d.warning;

  return (
    <section className={styles.card} aria-labelledby="mat-title">
      <div className={styles.statusHead}>
        <h2 id="mat-title" className={styles.h2}>
          {slotsLabel(m.slots, lang)}
        </h2>
        <span className={`${d.badge} ${tone}`}>{trMsg(lang, m.status_label)}</span>
      </div>
      {m.deadline && (
        <p className={styles.muted}>
          {t("Эцсийн хугацаа", "Deadline")}: <strong className={d.strong}>{dateTime(m.deadline)}</strong>
          {closed && t(" — хугацаа дууссан", " — closed")}
        </p>
      )}
      {m.status === "rejected" && m.note && (
        <div className={d.alert}>
          <strong>{t("Зохион байгуулагчийн тайлбар:", "Note from the organizer:")}</strong> {m.note}
        </div>
      )}
      {m.status === "approved" && <div className={d.okBox}>{t("Илгээсэн материал тань баталгаажсан.", "Your materials have been approved.")}</div>}

      {m.files.length > 0 && (
        <ul className={d.files}>
          {m.files.map((f) => {
            const slot = m.slots.find((s) => s.key === f.key);
            return (
              <li key={f.key}>
                <span>
                  {slot ? slotIcon(slot.types) : "📎"} {slotName(f, lang)}: {f.name}
                </span>
                <button type="button" className={d.link} onClick={() => download(f.key)}>
                  {t("Татах", "Download")}
                </button>
              </li>
            );
          })}
          {m.submitted_at && <li className={styles.muted}>{t("Илгээсэн", "Submitted")}: {dateTime(m.submitted_at)}</li>}
        </ul>
      )}

      {!closed && reg.status !== "cancelled" && m.slots.length > 0 && (
        <form className={d.upload} onSubmit={submit}>
          {m.slots.map((slot) => (
            <label key={slot.key}>
              <span>
                {slotIcon(slot.types)} {slotName(slot, lang)}{" "}
                <small className={styles.muted}>
                  ({slotHint(slot, lang)})
                  {uploaded[slot.key] &&
                    t(" — илгээсэн, шинээр сонговол солигдоно", " — submitted; choosing a new file replaces it")}
                </small>
              </span>
              <input
                key={`${slot.key}-${inputKey}`}
                type="file"
                accept={slot.accept}
                disabled={!!uploading}
                onChange={(e) => pick(slot.key, e.target.files?.[0])}
              />
              {errorText(errors[slot.key]) && <small className={d.err}>{trMsg(lang, errorText(errors[slot.key]) ?? "")}</small>}
            </label>
          ))}
          <FormError>{errorText(errors.detail) ?? errorText(errors.non_field_errors)}</FormError>
          {done && <p className={d.okText}>
              {t(
                "Амжилттай илгээгдлээ. Зохион байгуулагч хянаж баталгаажуулна.",
                "Submitted successfully. The organizer will review and approve it.",
              )}
            </p>}
          {uploading && <UploadBar upload={uploading} />}
          <div>
            <button type="submit" className="btn btn-primary" disabled={!!uploading}>
              {uploading
                ? t("Илгээж байна...", "Uploading...")
                : m.files.length
                  ? t("Шинэчилж илгээх", "Submit updated files")
                  : t("Илгээх", "Submit")}
            </button>
          </div>
          {(m.status === "approved" || m.status === "submitted") && (
            <p className={styles.muted} style={{ fontSize: "0.85rem" }}>
              {t(
                "Шинэ файл илгээвэл өмнөхийг нь орлож, дахин хянагдана.",
                "A new file replaces the previous one and will be reviewed again.",
              )}
            </p>
          )}
        </form>
      )}
    </section>
  );
}
