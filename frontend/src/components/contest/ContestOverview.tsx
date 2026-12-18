"use client";

import Link from "next/link";
import type { ContestRegistration } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateTime, money } from "@/lib/format";
import { pick, useLang, type Lang } from "@/lib/lang";
import { trMsg } from "@/lib/messages";
import styles from "./Contest.module.css";
import ContestGuide from "./ContestGuide";
import { useContest, useMyRegistration } from "./useContest";


type StepState = "done" | "current" | "todo" | "warn";

function steps(reg: ContestRegistration, lang: Lang): { label: string; sub: string; state: StepState }[] {
  const t = (mn: string, en: string) => pick(lang, mn, en);
  const paidMembers = reg.covered_members;
  const paid = reg.status === "paid";
  const m = reg.materials;
  const sent = m.status === "submitted" || m.status === "approved";
  return [
    { 
      label: t("Тэмцээнд бүртгүүлсэн", "Registered for the contest"),
      sub: `«${reg.team_name}» · ${reg.members.length} ${t("гишүүн", "members")}`,
      state: "done" },
    {
      label: t("Хураамж баталгаажсан", "Fee confirmed"),
      sub: paid
        ? t("Бүх гишүүний хураамж орсон", "Fees received for all members")
        : t(
            `${paidMembers}/${reg.members.length} гишүүний хураамж орсон · үлдэгдэл ${money(reg.remaining_amount)}`,
            `Fees received for ${paidMembers} of ${reg.members.length} members · ${money(reg.remaining_amount)} remaining`,
          ),
      state: paid ? "done" : "current",
    },
    {
      label: t("Материал илгээгдсэн", "Materials submitted"),
      sub:
        m.status === "rejected"
          ? t("Засах шаардлагатай", "Changes needed")
          : sent
            ? trMsg(lang, m.status_label)
            : m.deadline
              ? t(`${dateTime(m.deadline)}-с өмнө`, `Before ${dateTime(m.deadline)}`)
              : t("Илгээгээгүй", "Not submitted"),
      state: m.status === "rejected" ? "warn" : sent ? "done" : paid ? "current" : "todo",
    },
    {
      label: t("Бүртгэл дууссан", "Registration complete"),
      sub: paid && m.status === "approved" 
        ? t("Тэмцээнд оролцоход бэлэн", "Ready to compete")
        : t("Хураамж, материал баталгаажсаны дараа", "After your fee and materials are confirmed"),
      state: paid && m.status === "approved" ? "done" : "todo",
    },
  ];
}

export default function ContestOverview({ slug }: { slug: string }) {
  const { lang, t } = useLang();
  const { contest, error } = useContest(slug);
  const { registration, cancelled, loaded } = useMyRegistration(slug);
  const { user, openAuth } = useAuth();

  if (error) return <div className={styles.card}>{trMsg(lang, error)}</div>;
  if (!contest) return <div className={styles.card}>{t("Ачаалж байна...", "Loading...")}</div>;
  // Зөвхөн косплей тэмцээн сайтаар бүртгэл авна; бусад тэмцээнд (карт тоглоом, дуу гэх мэт) зөвхөн удирдамж.
  const registers = contest.has_registration;

  return (
    <>
      <section className={`${styles.card} ${styles.status}`} aria-label={t("Миний бүртгэлийн төлөв", "My registration status")}>
        <div className={styles.statusHead}>
          <div>
            <span className={styles.eyebrow}>{t("Тэмцээн", "Contest")}</span>
            <h1>{t(contest.name, contest.name_en)}</h1>
          </div>
          {registers && loaded && registration && (
            <Link href={`/contest/${slug}/registration`} className="btn btn-primary">
              {t("Бүртгэл", "Registration")}
            </Link>
          )}
          {registers && loaded && !registration && contest.is_accepting && (
            user ? (
              <Link href={`/contest/${slug}/register`} className="btn btn-primary">
                {cancelled ? t("Дахин бүртгүүлэх", "Register again") : t("Бүртгүүлэх", "Register")}
              </Link>
            ) : (
              <button type="button" className="btn btn-primary" onClick={() => openAuth("login")}>
                {t("Бүртгүүлэх", "Register")}
              </button>
            )
          )}
        </div>

        {registers && !loaded && <p className={styles.muted}>{t("Ачаалж байна...", "Loading...")}</p>}
        {registers && loaded && registration && (
          <ol className={styles.steps}>
            {steps(registration, lang).map((s, i) => (
              <li key={s.label} className={styles[s.state]}>
                <span className={styles.dot} aria-hidden="true">
                  {s.state === "done" ? "✓" : s.state === "warn" ? "!" : i + 1}
                </span>
                <span className={styles.stepText}>
                  <strong>{s.label}</strong>
                  <small>{s.sub}</small>
                </span>
              </li>
            ))}
          </ol>
        )}
        {registers && loaded && !registration && cancelled && (
          <div className={styles.cancelled} role="status">
            <strong>
              {t(
                `«${cancelled.team_name}» багийн бүртгэл цуцлагдсан байна.`,
                `The registration of team «${cancelled.team_name}» has been cancelled.`,
              )}
            </strong>
            <span>
              {contest.is_accepting
                ? t(
                    "Дахин бүртгүүлэх боломжтой. Асуух зүйл байвал зохион байгуулагчтай холбогдоно уу.",
                    "You can register again. If you have any questions, please contact the organizer.",
                  )
                : t(
                    "Бүртгэл нээгдэхэд дахин бүртгүүлэх боломжтой. Асуух зүйл байвал зохион байгуулагчтай холбогдоно уу.",
                    "You can register again when registration opens. If you have any questions, please contact the organizer.",
                  )}
            </span>
          </div>
        )}
        {registers && loaded && !registration && (
          <p className={styles.muted}>
            {contest.is_accepting
              ? user
                ? cancelled
                  ? ""
                  : t("Та одоогоор бүртгүүлээгүй байна.", "You have not registered yet.")
                : t("Бүртгүүлэхийн тулд эхлээд нэвтэрнэ үү.", "Please log in to register.")
              : contest.is_full
                ? t(`Бүртгэл дүүрсэн байна (${contest.max_teams} баг).`, `Registration is full (${contest.max_teams} teams).`)
                : t("Бүртгэл одоогоор хаалттай байна. Тун удахгүй нээгдэнэ.", "Registration is currently closed. It will open soon.")}
          </p>
        )}
      </section>

      <section className={styles.card} aria-labelledby="rules-title">
        <h2 id="rules-title" className={styles.h2}>
          {t("Тэмцээний удирдамж", "Contest guidelines")}
        </h2>
        <ContestGuide contest={contest} />
      </section>
    </>
  );
}
