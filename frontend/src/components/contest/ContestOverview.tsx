"use client";

import Link from "next/link";
import type { ContestRegistration } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateTime, money } from "@/lib/format";
import styles from "./Contest.module.css";
import ContestGuide from "./ContestGuide";
import { useContest, useMyRegistration } from "./useContest";


type StepState = "done" | "current" | "todo" | "warn";

function steps(reg: ContestRegistration): { label: string; sub: string; state: StepState }[] {
  const paidMembers = reg.covered_members;
  const paid = reg.status === "paid";
  const m = reg.materials;
  const sent = m.status === "submitted" || m.status === "approved";
  return [
    { label: "Тэмцээнд бүртгүүлсэн", sub: `«${reg.team_name}» · ${reg.members.length} гишүүн`, state: "done" },
    {
      label: "Хураамж баталгаажсан",
      sub: paid
        ? "Бүх гишүүний хураамж орсон"
        : `${paidMembers}/${reg.members.length} гишүүний хураамж орсон · үлдэгдэл ${money(reg.remaining_amount)}`,
      state: paid ? "done" : "current",
    },
    {
      label: "Материал илгээгдсэн",
      sub:
        m.status === "rejected"
          ? "Засах шаардлагатай"
          : sent
            ? m.status_label
            : m.deadline
              ? `${dateTime(m.deadline)}-с өмнө`
              : "Илгээгээгүй",
      state: m.status === "rejected" ? "warn" : sent ? "done" : paid ? "current" : "todo",
    },
    {
      label: "Бүртгэл дууссан",
      sub: paid && m.status === "approved" ? "Тэмцээнд оролцоход бэлэн" : "Хураамж, материал баталгаажсаны дараа",
      state: paid && m.status === "approved" ? "done" : "todo",
    },
  ];
}

export default function ContestOverview({ slug }: { slug: string }) {
  const { contest, error } = useContest(slug);
  const { registration, cancelled, loaded } = useMyRegistration(slug);
  const { user, openAuth } = useAuth();

  if (error) return <div className={styles.card}>{error}</div>;
  if (!contest) return <div className={styles.card}>Ачаалж байна...</div>;
  // «Зөвхөн удирдамж» тэмцээн (карт тоглоом, дуу гэх мэт) — сайтаар бүртгэл авахгүй, төлөв харуулахгүй.
  const registers = contest.form_type !== "announcement";

  return (
    <>
      <section className={`${styles.card} ${styles.status}`} aria-label="Миний бүртгэлийн төлөв">
        <div className={styles.statusHead}>
          <div>
            <span className={styles.eyebrow}>Тэмцээн</span>
            <h1>{contest.name}</h1>
          </div>
          {registers && loaded && registration && (
            <Link href={`/contest/${slug}/registration`} className="btn btn-primary">
              Бүртгэл
            </Link>
          )}
          {registers && loaded && !registration && contest.is_accepting && (
            user ? (
              <Link href={`/contest/${slug}/register`} className="btn btn-primary">
                {cancelled ? "Дахин бүртгүүлэх" : "Бүртгүүлэх"}
              </Link>
            ) : (
              <button type="button" className="btn btn-primary" onClick={() => openAuth("login")}>
                Бүртгүүлэх
              </button>
            )
          )}
        </div>

        {registers && !loaded && <p className={styles.muted}>Ачаалж байна...</p>}
        {registers && loaded && registration && (
          <ol className={styles.steps}>
            {steps(registration).map((s, i) => (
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
            <strong>«{cancelled.team_name}» багийн бүртгэл цуцлагдсан байна.</strong>
            <span>
              {contest.is_accepting
                ? "Дахин бүртгүүлэх боломжтой. Асуух зүйл байвал зохион байгуулагчтай холбогдоно уу."
                : "Бүртгэл нээгдэхэд дахин бүртгүүлэх боломжтой. Асуух зүйл байвал зохион байгуулагчтай холбогдоно уу."}
            </span>
          </div>
        )}
        {registers && loaded && !registration && (
          <p className={styles.muted}>
            {contest.is_accepting
              ? user
                ? cancelled
                  ? ""
                  : "Та одоогоор бүртгүүлээгүй байна."
                : "Бүртгүүлэхийн тулд эхлээд нэвтэрнэ үү."
              : contest.is_full
                ? `Бүртгэл дүүрсэн байна (${contest.max_teams} баг).`
                : "Бүртгэл одоогоор хаалттай байна. Тун удахгүй нээгдэнэ."}
          </p>
        )}
      </section>

      <section className={styles.card} aria-labelledby="rules-title">
        <h2 id="rules-title" className={styles.h2}>
          Тэмцээний удирдамж
        </h2>
        <ContestGuide contest={contest} />
      </section>
    </>
  );
}
