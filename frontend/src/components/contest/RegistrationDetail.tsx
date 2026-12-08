"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { ApiError, errorText, type ContestRegistration, type SharedRegistration } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { downloadMaterial } from "@/lib/download";
import { dateTime, money } from "@/lib/format";
import { checkFile, slotHint, slotIcon, slotsLabel } from "@/lib/materials";
import CopyCode from "../ui/CopyCode";
import { FormError } from "../ui/Field";
import styles from "./Contest.module.css";
import d from "./RegistrationDetail.module.css";
import { useMyRegistration } from "./useContest";

export default function RegistrationDetail({ slug }: { slug: string }) {
  const { user, ready, openAuth } = useAuth();
  const { registration: reg, cancelled, setRegistration, loaded } = useMyRegistration(slug);

  if (!ready || (user && !loaded)) return <div className={styles.card}>Ачаалж байна...</div>;
  if (!user) {
    return (
      <div className={styles.card}>
        <p>Бүртгэлээ харахын тулд нэвтэрнэ үү.</p>
        <button type="button" className="btn btn-primary" onClick={() => openAuth("login")} style={{ alignSelf: "flex-start" }}>
          Нэвтрэх
        </button>
      </div>
    );
  }
  if (!reg) {
    return (
      <div className={styles.card}>
        <p>
          {cancelled
            ? `«${cancelled.team_name}» багийн бүртгэл цуцлагдсан байна.`
            : "Та энэ тэмцээнд бүртгүүлээгүй байна."}
        </p>
        <Link href={`/contest/${slug}`} className="btn btn-ghost" style={{ alignSelf: "flex-start" }}>
          ← Тэмцээний хуудас
        </Link>
      </div>
    );
  }

  return (
    <>
      <div className={styles.card}>
        <Link href={`/contest/${slug}`} className={d.back}>
          ← {reg.contest}
        </Link>
        <div className={styles.statusHead}>
          <div>
            <span className={styles.eyebrow}>Миний бүртгэл</span>
            <h1>«{reg.team_name}»</h1>
            <p className={styles.muted}>
              {reg.members.length} гишүүн · Үзүүлбэр {reg.performance_label} · Холбоо барих {reg.contact_phone}
            </p>
          </div>
          <span className={`${d.badge} ${reg.status === "paid" ? d.good : d.warning}`}>{reg.status_label}</span>
        </div>
        {reg.can_edit && (
          <Link href={`/contest/${slug}/registration/edit`} className="btn btn-ghost" style={{ alignSelf: "flex-start" }}>
            Мэдээлэл засах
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
        Багийн холбоос
      </h2>
      <p className={styles.muted}>
        Энэ холбоосыг багийн гишүүддээ илгээгээрэй. Нээсэн хүн нэвтрэхгүйгээр багийн бүртгэл, төлбөрийн мэдээлэл, кодыг
        харж хураамжаа шилжүүлж болно.
      </p>
      <p className={d.alert} role="note">
        <strong>Анхаар:</strong> Холбоосыг зөвхөн багийнхаа гишүүдэд өгнө үү. Холбоостой хэн ч танай багийн гишүүдийн
        нэр, төлбөрийн мэдээллийг харж чадна. Тиймээс нийтийн group, сошиал хуудсанд бүү тавиарай.
      </p>
      <div className={d.share}>
        <input readOnly value={url} aria-label="Багийн холбоос" onFocus={(e) => e.currentTarget.select()} />
        <button type="button" className="btn btn-primary" onClick={copy}>
          {copied ? "Хуулагдлаа ✓" : "Хуулах"}
        </button>
        {canShare && (
          <button
            type="button"
            className="btn btn-ghost"
            onClick={() => navigator.share({ title: "Багийн косплей тэмцээний бүртгэл", url }).catch(() => {})}
          >
            Илгээх
          </button>
        )}
      </div>
    </section>
  );
}

export function Payment({ reg }: { reg: ContestRegistration | SharedRegistration }) {
  const percent = reg.amount_due ? Math.min(100, (reg.paid_amount / reg.amount_due) * 100) : 100;

  return (
    <section className={styles.card} aria-labelledby="pay-title">
      <h2 id="pay-title" className={styles.h2}>
        Оролцогчийн хураамж
      </h2>

      <div className={d.summary}>
        <div>
          <span>Нийт</span>
          <strong>{money(reg.amount_due)}</strong>
          <small>
            {money(reg.fee_per_member)} × {reg.members.length} гишүүн
          </small>
        </div>
        <div>
          <span>Төлсөн</span>
          <strong>{money(reg.paid_amount)}</strong>
          <small>
            {reg.covered_members}/{reg.members.length} гишүүний хураамж
          </small>
        </div>
        <div>
          <span>Үлдэгдэл</span>
          <strong className={reg.remaining_amount > 0 ? d.due : ""}>{money(reg.remaining_amount)}</strong>
        </div>
      </div>
      <div className={d.progress} role="progressbar" aria-valuenow={Math.round(percent)} aria-valuemin={0} aria-valuemax={100}>
        <span style={{ width: `${percent}%` }} />
      </div>

      {reg.status !== "paid" && reg.amount_due > 0 && (
        <div className={d.howto}>
          <h3 className={styles.h3}>Хураамжаа хэрхэн төлөх вэ?</h3>
          <div className={d.teamCode}>
            <span>Танай багийн төлбөрийн код</span>
            <CopyCode code={reg.payment_code} large />
          </div>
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
          <dl className={d.bank}>
            <div>
              <dt>Банк</dt>
              <dd>{reg.bank.bank}</dd>
            </div>
            <div>
              <dt>Дансны дугаар</dt>
              <dd>{reg.bank.account_number ? <CopyCode code={reg.bank.account_number} /> : "Тун удахгүй"}</dd>
            </div>
            {reg.bank.iban && (
              <div>
                <dt>IBAN (гадаад болон зарим банкнаас шилжүүлэхэд)</dt>
                <dd>
                  <CopyCode code={reg.bank.iban} />
                </dd>
              </div>
            )}
            {reg.bank.account_holder && (
              <div>
                <dt>Хүлээн авагч</dt>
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
              <th>Гишүүн</th>
              <th>Дүр</th>
              <th>Фандом</th>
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

function Materials({ reg, onUpdated }: { reg: ContestRegistration; onUpdated: (r: ContestRegistration) => void }) {
  const { authApi } = useAuth();
  // Хэсэг бүрт сонгосон файл (түлхүүрээр). Input-ийг key солиж цэвэрлэнэ.
  const [picked, setPicked] = useState<Record<string, File>>({});
  const [inputKey, setInputKey] = useState(0);
  const [busy, setBusy] = useState("");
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
    // Файл бүрийг тусдаа хүсэлтээр — нэг хүсэлт серверийн 200MB хязгаарт багтана.
    const left = { ...picked };
    try {
      for (const slot of chosen) {
        setBusy(slot.label);
        const body = new FormData();
        body.append(slot.key, picked[slot.key]);
        onUpdated(await authApi<ContestRegistration>(`/contest/registrations/${reg.id}/materials/`, { method: "POST", body }));
        delete left[slot.key];
      }
      setDone(true);
    } catch (err) {
      setErrors(err instanceof ApiError ? err.errors : { detail: "Алдаа гарлаа." });
    } finally {
      // Амжилттай илгээгдсэнийг жагсаалтаас хасна; алдаатай нь сонгогдсон хэвээр.
      setPicked(left);
      if (!Object.keys(left).length) setInputKey((k) => k + 1);
      setBusy("");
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
          {slotsLabel(m.slots)}
        </h2>
        <span className={`${d.badge} ${tone}`}>{m.status_label}</span>
      </div>
      {m.deadline && (
        <p className={styles.muted}>
          Эцсийн хугацаа: <strong className={d.strong}>{dateTime(m.deadline)}</strong>
          {closed && " — хугацаа дууссан"}
        </p>
      )}
      {m.status === "rejected" && m.note && (
        <div className={d.alert}>
          <strong>Зохион байгуулагчийн тайлбар:</strong> {m.note}
        </div>
      )}
      {m.status === "approved" && <div className={d.okBox}>Илгээсэн материал тань баталгаажсан.</div>}

      {m.files.length > 0 && (
        <ul className={d.files}>
          {m.files.map((f) => {
            const slot = m.slots.find((s) => s.key === f.key);
            return (
              <li key={f.key}>
                <span>
                  {slot ? slotIcon(slot.types) : "📎"} {f.label}: {f.name}
                </span>
                <button type="button" className={d.link} onClick={() => download(f.key)}>
                  Татах
                </button>
              </li>
            );
          })}
          {m.submitted_at && <li className={styles.muted}>Илгээсэн: {dateTime(m.submitted_at)}</li>}
        </ul>
      )}

      {!closed && reg.status !== "cancelled" && m.slots.length > 0 && (
        <form className={d.upload} onSubmit={submit}>
          {m.slots.map((slot) => (
            <label key={slot.key}>
              <span>
                {slotIcon(slot.types)} {slot.label}{" "}
                <small className={styles.muted}>
                  ({slotHint(slot)}){uploaded[slot.key] ? " — илгээсэн, шинээр сонговол солигдоно" : ""}
                </small>
              </span>
              <input
                key={`${slot.key}-${inputKey}`}
                type="file"
                accept={slot.accept}
                onChange={(e) => pick(slot.key, e.target.files?.[0])}
              />
              {errorText(errors[slot.key]) && <small className={d.err}>{errorText(errors[slot.key])}</small>}
            </label>
          ))}
          <FormError>{errorText(errors.detail) ?? errorText(errors.non_field_errors)}</FormError>
          {done && <p className={d.okText}>Амжилттай илгээгдлээ. Зохион байгуулагч хянаж баталгаажуулна.</p>}
          <div>
            <button type="submit" className="btn btn-primary" disabled={!!busy}>
              {busy ? `Илгээж байна: ${busy}...` : m.files.length ? "Шинэчилж илгээх" : "Илгээх"}
            </button>
          </div>
          {(m.status === "approved" || m.status === "submitted") && (
            <p className={styles.muted} style={{ fontSize: "0.85rem" }}>
              Шинэ файл илгээвэл өмнөхийг нь орлож, дахин хянагдана.
            </p>
          )}
        </form>
      )}
    </section>
  );
}
