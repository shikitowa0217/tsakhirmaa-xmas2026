"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { api, ApiError, errorText, type ApiErrors, type Contest, type ContestRegistration } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateTime, money } from "@/lib/format";
import { slotsLabel } from "@/lib/materials";
import Field, { FormError, fieldStyles } from "../ui/Field";
import styles from "./ContestForm.module.css";
import { useMyRegistration } from "./useContest";

type Member = { name: string; character: string; fandom: string };

const MEMBER_OPTIONS = [3, 4, 5, 6, 7] as const;
// Удирдамжийн дагуу — backend-ийн PERFORMANCE_LABELS-тэй ижил байх ёстой.
const PERFORMANCE: Record<number, string> = {
  3: "2 мин",
  4: "3 мин",
  5: "4 мин",
  6: "5 мин",
  7: "6 мин",
};

const emptyMember = (): Member => ({ name: "", character: "", fandom: "" });

function resize(members: Member[], count: number): Member[] {
  return Array.from({ length: count }, (_, i) => members[i] ?? emptyMember());
}

export default function ContestForm({ slug }: { slug: string }) {
  const { user, ready, openAuth, authApi } = useAuth();
  const router = useRouter();
  const mine = useMyRegistration(slug);
  const [contest, setContest] = useState<Contest | null>(null);
  const [loadError, setLoadError] = useState("");

  const [teamName, setTeamName] = useState("");
  // null = хэрэглэгч өөрчлөөгүй → бүртгэлийн имэйл/утсыг санал болгоно.
  const [emailInput, setEmail] = useState<string | null>(null);
  const [phoneInput, setPhone] = useState<string | null>(null);
  const [count, setCount] = useState(3);
  const [members, setMembers] = useState<Member[]>(() => resize([], 3));

  const [errors, setErrors] = useState<ApiErrors>({});
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    api<Contest[]>("/contest/")
      .then((list) => {
        const found = list.find((c) => c.slug === slug);
        if (found) setContest(found);
        else setLoadError("Тэмцээн олдсонгүй.");
      })
      .catch((e: ApiError) => setLoadError(errorText(e.errors.detail) ?? "Мэдээлэл ачаалж чадсангүй."));
  }, [slug]);

  const chooseCount = (n: number) => {
    setCount(n);
    setMembers((m) => resize(m, n));
  };

  const email = emailInput ?? user?.email ?? "";
  const phone = phoneInput ?? user?.phone ?? "";

  const updateMember = (i: number, field: keyof Member, value: string) =>
    setMembers((m) => m.map((member, j) => (j === i ? { ...member, [field]: value } : member)));

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setErrors({});
    try {
      await authApi<ContestRegistration>(`/contest/${slug}/registrations/`, {
        method: "POST",
        body: JSON.stringify({
          team_name: teamName,
          contact_email: email,
          contact_phone: phone,
          member_count: count,
          members,
        }),
      });
      // Бүртгэлийн хуудсанд төлбөрийн код, ая/зохиол байршуулах хэсэг бий.
      router.replace(`/contest/${slug}/registration`);
    } catch (err) {
      setErrors(err instanceof ApiError ? err.errors : { detail: "Алдаа гарлаа." });
      // Эхний алдаатай талбар руу гүйлгэнэ.
      requestAnimationFrame(() =>
        document.querySelector(`[data-invalid], .${fieldStyles.error}, .${fieldStyles.formError}`)?.scrollIntoView({ behavior: "smooth", block: "center" }),
      );
    } finally {
      setSubmitting(false);
    }
  };

  if (loadError) return <Notice title="Алдаа" text={loadError} />;
  if (!contest || !ready) return <div className={styles.card}>Ачаалж байна...</div>;
  if (user && !mine.loaded) return <div className={styles.card}>Ачаалж байна...</div>;
  if (mine.registration) {
    return (
      <div className={styles.card}>
        <div className={styles.head}>
          <span className={styles.eyebrow}>{contest.name}</span>
          <h1>Та бүртгүүлсэн байна</h1>
          <p className={styles.fee}>«{mine.registration.team_name}» баг</p>
        </div>
        <div className={styles.authActions}>
          <Link href={`/contest/${slug}/registration`} className="btn btn-primary">
            Бүртгэл
          </Link>
        </div>
      </div>
    );
  }

  const header = (
    <div className={styles.head}>
      <span className={styles.eyebrow}>Тэмцээнд бүртгүүлэх</span>
      <h1>{contest.name}</h1>
      {contest.fee > 0 && (
        <p className={styles.fee}>
          Оролцогчийн хураамж: <strong>{money(contest.fee)}</strong> / гишүүн
        </p>
      )}
    </div>
  );

  if (!contest.is_accepting) {
    return (
      <div className={styles.card}>
        {header}
        <p className={styles.closed}>Бүртгэл одоогоор хаалттай байна. Тун удахгүй нээгдэнэ.</p>
        <Link href="/" className="btn btn-ghost">Нүүр хуудас</Link>
      </div>
    );
  }

  if (!user) {
    return (
      <div className={styles.card}>
        {header}
        <p className={styles.closed}>Тэмцээнд бүртгүүлэхийн тулд эхлээд нэвтэрнэ үү.</p>
        <div className={styles.authActions}>
          <button type="button" className="btn btn-primary" onClick={() => openAuth("login")}>
            Нэвтрэх
          </button>
          <button type="button" className="btn btn-ghost" onClick={() => openAuth("register")}>
            Бүртгүүлэх
          </button>
        </div>
      </div>
    );
  }

  // members алдаа нь нийтлэг текст эсвэл гишүүн тус бүрийн объект байж болно.
  const membersError = errorText(errors.members);
  // DRF гишүүн тус бүрийн алдааг массив эсвэл {"0": {...}} объект хэлбэрээр буцаадаг.
  const memberErrors: Record<number, ApiErrors> =
    !membersError && errors.members && typeof errors.members === "object"
      ? (errors.members as Record<number, ApiErrors>)
      : {};
  const generalError = errorText(errors.non_field_errors) ?? errorText(errors.detail);

  return (
    <form className={styles.card} onSubmit={submit} noValidate>
      {header}

      <fieldset className={styles.section}>
        <legend>Багийн мэдээлэл</legend>
        <Field label="Багийн нэр" error={errorText(errors.team_name)}>
          <input value={teamName} onChange={(e) => setTeamName(e.target.value)} required maxLength={150} />
        </Field>
        <div className={styles.grid2}>
          <Field label="Холбоо барих имэйл" error={errorText(errors.contact_email)}>
            <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" />
          </Field>
          <Field label="Холбоо барих утас" error={errorText(errors.contact_phone)}>
            <input
              type="tel"
              inputMode="numeric"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              placeholder="99112233"
              required
              autoComplete="tel"
            />
          </Field>
        </div>
        <p className={styles.contactNote} role="note">
          Тэмцээнтэй холбоотой мэдээлэл энэ имэйл, утас руу очно. Жишээ нь материалыг засуулахаар буцаасан тухай
          мэдэгдэл. Тиймээс байнга шалгадаг имэйл, утсаа бичээрэй. Өөрийн утасгүй бол эцэг эхийнхээ утсыг бичиж болно.
        </p>
      </fieldset>

      <fieldset className={styles.section}>
        <legend>Гишүүдийн тоо</legend>
        <div className={styles.counts} role="radiogroup" aria-label="Гишүүдийн тоо">
          {MEMBER_OPTIONS.map((n) => (
            <button
              key={n}
              type="button"
              role="radio"
              aria-checked={count === n}
              className={`${styles.count} ${count === n ? styles.countActive : ""}`}
              onClick={() => chooseCount(n)}
            >
              {n}
            </button>
          ))}
        </div>
        <p className={styles.duration}>
          Үзүүлбэрийн урт: <strong>{PERFORMANCE[count]}</strong>
        </p>
        <FormError>{errorText(errors.member_count)}</FormError>
      </fieldset>

      <fieldset className={styles.section}>
        <legend>Гишүүд ({members.length})</legend>
        <FormError>{membersError}</FormError>
        <ol className={styles.members}>
          {members.map((m, i) => {
            const err = memberErrors[i] ?? {};
            return (
              <li key={i} className={styles.member}>
                <span className={styles.num}>{i + 1}</span>
                <Field label="Нэр" error={errorText(err.name)}>
                  <input value={m.name} onChange={(e) => updateMember(i, "name", e.target.value)} required />
                </Field>
                <Field label="Дүр" error={errorText(err.character)}>
                  <input value={m.character} onChange={(e) => updateMember(i, "character", e.target.value)} required />
                </Field>
                <Field label="Фандом" error={errorText(err.fandom)}>
                  <input value={m.fandom} onChange={(e) => updateMember(i, "fandom", e.target.value)} required />
                </Field>
              </li>
            );
          })}
        </ol>
      </fieldset>

      <div className={styles.notice} role="note">
        <strong>Анхааруулга</strong>
        <ul>
          {contest.fee > 0 && (
            <li>
              Бүртгэлийн хураамж: {money(contest.fee)} × {members.length} гишүүн ={" "}
              <strong>{money(contest.fee * members.length)}</strong>. Бүртгүүлсний дараа танай багт нэг төлбөрийн код
              өгөгдөнө. Гишүүд тус тусдаа ч, хэд хэдээрээ нийлж ч тэр кодоор шилжүүлж болно. Нийт хураамж
              төлөгдсөний дараа бүртгэл баталгаажна.
            </li>
          )}
          {contest.materials_deadline && contest.material_slots.length > 0 && (
            <li>
              Материалаа ({slotsLabel(contest.material_slots)}) <strong>{dateTime(contest.materials_deadline)}</strong>-с
              өмнө «Миний бүртгэл» хэсэгт байршуулах шаардлагатай.
            </li>
          )}
          <li>Төлбөрийн код, дансны мэдээлэл болон бүртгэлийн явцаа «Миний бүртгэл» хэсгээс харна.</li>
        </ul>
      </div>

      <FormError>{generalError}</FormError>

      <div className={styles.submit}>
        <button type="submit" className="btn btn-primary" disabled={submitting}>
          {submitting ? "Илгээж байна..." : "Бүртгүүлэх"}
        </button>
      </div>
    </form>
  );
}

function Notice({ title, text }: { title: string; text: string }) {
  return (
    <div className={styles.card}>
      <div className={styles.head}>
        <h1>{title}</h1>
      </div>
      <p>{text}</p>
    </div>
  );
}
