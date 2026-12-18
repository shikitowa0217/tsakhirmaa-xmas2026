"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { api, ApiError, errorText, type ApiErrors, type Contest, type ContestRegistration } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateTime, money } from "@/lib/format";
import { useLang } from "@/lib/lang";
import { slotsLabel } from "@/lib/materials";
import { trMsg } from "@/lib/messages";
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

/** Шинээр бүртгүүлэх, эсвэл `edit` үед өөрийн бүртгэлийн мэдээллийг засах маягт. */
export default function ContestForm({ slug, edit = false }: { slug: string; edit?: boolean }) {
  const { user, ready, openAuth, authApi } = useAuth();
  const { lang, t } = useLang();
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

  // Засах үед одоогийн бүртгэлийн мэдээллээр нэг удаа бөглөнө.
  const existing = edit ? mine.registration : null;
  const [prefilledId, setPrefilledId] = useState<number | null>(null);
  if (existing && prefilledId !== existing.id) {
    setPrefilledId(existing.id);
    setTeamName(existing.team_name);
    setEmail(existing.contact_email);
    setPhone(existing.contact_phone);
    setCount(existing.member_count);
    setMembers(existing.members.map(({ name, character, fandom }) => ({ name, character, fandom })));
  }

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
      const url = existing ? `/contest/registrations/${existing.id}/` : `/contest/${slug}/registrations/`;
      await authApi<ContestRegistration>(url, {
        method: existing ? "PUT" : "POST",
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

  if (loadError) return <Notice title={t("Алдаа", "Error")} text={trMsg(lang, loadError)} />;
  if (!contest || !ready) return <div className={styles.card}>{t("Ачаалж байна...", "Loading...")}</div>;
  if (user && !mine.loaded) return <div className={styles.card}>{t("Ачаалж байна...", "Loading...")}</div>;
  if (edit && !user) {
    return (
      <div className={styles.card}>
        <p className={styles.closed}>{t("Бүртгэлээ засахын тулд нэвтэрнэ үү.", "Please log in to edit your registration.")}</p>
        <div className={styles.authActions}>
          <button type="button" className="btn btn-primary" onClick={() => openAuth("login")}>
            {t("Нэвтрэх", "Log in")}
          </button>
        </div>
      </div>
    );
  }
  if (edit && !existing) {
    return (
      <div className={styles.card}>
        <p className={styles.closed}>{t("Та энэ тэмцээнд бүртгүүлээгүй байна.", "You have not registered for this contest.")}</p>
        <Link href={`/contest/${slug}`} className="btn btn-ghost">{t("← Тэмцээний хуудас", "← Contest page")}</Link>
      </div>
    );
  }
  if (existing && !existing.can_edit) {
    return (
      <div className={styles.card}>
        <div className={styles.head}>
          <span className={styles.eyebrow}>{t(contest.name, contest.name_en)}</span>
          <h1>{t("Засах боломжгүй", "Editing is closed")}</h1>
        </div>
        <p className={styles.closed}>
          {t(
            "Бүртгэлийн хугацаа дууссан тул мэдээллээ засах боломжгүй. Өөрчлөлт хийх шаардлагатай бол зохион байгуулагчтай холбогдоно уу.",
            "The registration period has ended, so your details can no longer be edited. If you need to make a change, please contact the organizer.",
          )}
        </p>
        <div className={styles.authActions}>
          <Link href={`/contest/${slug}/registration`} className="btn btn-primary">
            {t("Бүртгэл", "Registration")}
          </Link>
        </div>
      </div>
    );
  }
  if (mine.registration && !edit) {
    return (
      <div className={styles.card}>
        <div className={styles.head}>
          <span className={styles.eyebrow}>{t(contest.name, contest.name_en)}</span>
          <h1>{t("Та бүртгүүлсэн байна", "You are already registered")}</h1>
          <p className={styles.fee}>{t(`«${mine.registration.team_name}» баг`, `Team «${mine.registration.team_name}»`)}</p>
        </div>
        <div className={styles.authActions}>
          <Link href={`/contest/${slug}/registration`} className="btn btn-primary">
            {t("Бүртгэл", "Registration")}
          </Link>
        </div>
      </div>
    );
  }

  // Засахад бүртгүүлэх үеийн хураамж хэрэглэгдэнэ.
  const fee = existing ? existing.fee_per_member : contest.fee;
  // Төлбөр баталгаажсан бол гишүүдийн тоог өөрчлөхгүй (backend мөн шалгана).
  const countLocked = !!existing && existing.status === "paid" && existing.fee_per_member > 0;

  const header = existing ? (
    <div className={styles.head}>
      <span className={styles.eyebrow}>{t(contest.name, contest.name_en)}</span>
      <h1>{t("Бүртгэлийн мэдээлэл засах", "Edit registration")}</h1>
      <p className={styles.fee}>{t(`«${existing.team_name}» баг`, `Team «${existing.team_name}»`)}</p>
    </div>
  ) : (
    <div className={styles.head}>
      <span className={styles.eyebrow}>{t("Тэмцээнд бүртгүүлэх", "Contest registration")}</span>
      <h1>{t(contest.name, contest.name_en)}</h1>
      {contest.fee > 0 && (
        <p className={styles.fee}>
          {t("Оролцогчийн хураамж", "Participation fee")}: <strong>{money(contest.fee)}</strong> / {t("гишүүн", "member")}
        </p>
      )}
    </div>
  );

  if (!existing && !contest.is_accepting) {
    return (
      <div className={styles.card}>
        {header}
        <p className={styles.closed}>
          {t("Бүртгэл одоогоор хаалттай байна. Тун удахгүй нээгдэнэ.", "Registration is currently closed. It will open soon.")}
        </p>
        <Link href="/" className="btn btn-ghost">{t("Нүүр хуудас", "Home")}</Link>
      </div>
    );
  }

  if (!user) {
    return (
      <div className={styles.card}>
        {header}
        <p className={styles.closed}>{t("Тэмцээнд бүртгүүлэхийн тулд эхлээд нэвтэрнэ үү.", "Please log in to register for the contest.")}</p>
        <div className={styles.authActions}>
          <button type="button" className="btn btn-primary" onClick={() => openAuth("login")}>
            {t("Нэвтрэх", "Log in")}
          </button>
          <button type="button" className="btn btn-ghost" onClick={() => openAuth("register")}>
            {t("Бүртгүүлэх", "Sign up")}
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
        <legend>{t("Багийн мэдээлэл", "Team details")}</legend>
        <Field label={t("Багийн нэр", "Team name")} error={errorText(errors.team_name)}>
          <input value={teamName} onChange={(e) => setTeamName(e.target.value)} required maxLength={150} />
        </Field>
        <div className={styles.grid2}>
          <Field label={t("Холбоо барих имэйл", "Contact email")} error={errorText(errors.contact_email)}>
            <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" />
          </Field>
          <Field label={t("Холбоо барих утас", "Contact phone")} error={errorText(errors.contact_phone)}>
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
          {t(
            "Тэмцээнтэй холбоотой мэдээлэл энэ имэйл, утас руу очно. Жишээ нь материалыг засуулахаар буцаасан тухай мэдэгдэл. Тиймээс байнга шалгадаг имэйл, утсаа бичээрэй. Өөрийн утасгүй бол эцэг эхийнхээ утсыг бичиж болно.",
            "Contest updates go to this email and phone, for example when your materials are returned for changes. Use an email and phone you check regularly. If you don't have your own phone, you can enter a parent's number.",
          )}
        </p>
      </fieldset>

      <fieldset className={styles.section}>
        <legend>{t("Гишүүдийн тоо", "Number of members")}</legend>
        <div className={styles.counts} role="radiogroup" aria-label={t("Гишүүдийн тоо", "Number of members")}>
          {MEMBER_OPTIONS.map((n) => (
            <button
              key={n}
              type="button"
              role="radio"
              aria-checked={count === n}
              className={`${styles.count} ${count === n ? styles.countActive : ""}`}
              disabled={countLocked && count !== n}
              onClick={() => chooseCount(n)}
            >
              {n}
            </button>
          ))}
        </div>
        <p className={styles.duration}>
          {t("Үзүүлбэрийн урт", "Performance length")}: <strong>{trMsg(lang, PERFORMANCE[count])}</strong>
        </p>
        {countLocked && (
          <p className={styles.contactNote} role="note">
            {t(
              "Төлбөр баталгаажсан тул гишүүдийн тоог өөрчлөх боломжгүй. Гишүүдийн нэр, дүр, фандомыг засаж болно.",
              "Your payment is confirmed, so the number of members cannot be changed. You can still edit members' names, characters and fandoms.",
            )}
          </p>
        )}
        <FormError>{errorText(errors.member_count)}</FormError>
      </fieldset>

      <fieldset className={styles.section}>
        <legend>
          {t("Гишүүд", "Members")} ({members.length})
        </legend>
        <FormError>{membersError}</FormError>
        <ol className={styles.members}>
          {members.map((m, i) => {
            const err = memberErrors[i] ?? {};
            return (
              <li key={i} className={styles.member}>
                <span className={styles.num}>{i + 1}</span>
                <Field label={t("Нэр", "Name")} error={errorText(err.name)}>
                  <input value={m.name} onChange={(e) => updateMember(i, "name", e.target.value)} required />
                </Field>
                <Field label={t("Дүр", "Character")} error={errorText(err.character)}>
                  <input value={m.character} onChange={(e) => updateMember(i, "character", e.target.value)} required />
                </Field>
                <Field label={t("Фандом", "Fandom")} error={errorText(err.fandom)}>
                  <input value={m.fandom} onChange={(e) => updateMember(i, "fandom", e.target.value)} required />
                </Field>
              </li>
            );
          })}
        </ol>
      </fieldset>

      {existing ? (
        fee > 0 && (
          <div className={styles.notice} role="note">
            <strong>{t("Анхааруулга", "Please note")}</strong>
            <ul>
              <li>
                {t("Бүртгэлийн хураамж", "Registration fee")}: {money(fee)} × {members.length} {t("гишүүн", "members")} ={" "}
                <strong>{money(fee * members.length)}</strong>.
                {members.length !== existing.member_count &&
                  t(
                    " Гишүүдийн тоо өөрчлөгдвөл нийт төлөх дүн мөн өөрчлөгдөнө.",
                    " Changing the number of members also changes the total amount due.",
                  )}
              </li>
            </ul>
          </div>
        )
      ) : (
      <div className={styles.notice} role="note">
        <strong>{t("Анхааруулга", "Please note")}</strong>
        <ul>
          {contest.fee > 0 && (
            <li>
              {t("Бүртгэлийн хураамж", "Registration fee")}: {money(contest.fee)} × {members.length}{" "}
              {t("гишүүн", "members")} = <strong>{money(contest.fee * members.length)}</strong>.{" "}
              {t(
                "Бүртгүүлсний дараа танай багт нэг төлбөрийн код өгөгдөнө. Гишүүд тус тусдаа ч, хэд хэдээрээ нийлж ч тэр кодоор шилжүүлж болно. Нийт хураамж төлөгдсөний дараа бүртгэл баталгаажна.",
                "After you register, your team receives one payment code. Members can transfer separately or together using that code. Your registration is confirmed once the full fee is paid.",
              )}
            </li>
          )}
          {contest.materials_deadline && contest.material_slots.length > 0 && (
            <li>
              {t("Материалаа", "Upload your materials")} ({slotsLabel(contest.material_slots, lang)}){" "}
              {t("", "under “My registration” before ")}
              <strong>{dateTime(contest.materials_deadline)}</strong>
              {t("-с өмнө «Миний бүртгэл» хэсэгт байршуулах шаардлагатай.", ".")}
            </li>
          )}
          <li>
            {t(
              "Төлбөрийн код, дансны мэдээлэл болон бүртгэлийн явцаа «Миний бүртгэл» хэсгээс харна.",
              "You can find your payment code, the bank details and your registration progress under “My registration”.",
            )}
          </li>
        </ul>
      </div>
      )}

      <FormError>{generalError}</FormError>

      <div className={styles.submit}>
        {existing && (
          <Link href={`/contest/${slug}/registration`} className="btn btn-ghost">
            {t("Болих", "Cancel")}
          </Link>
        )}
        <button type="submit" className="btn btn-primary" disabled={submitting}>
          {submitting
            ? t("Илгээж байна...", "Submitting...")
            : existing
              ? t("Хадгалах", "Save")
              : t("Бүртгүүлэх", "Register")}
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
