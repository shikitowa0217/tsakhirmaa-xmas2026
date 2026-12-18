"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { api, ApiError, type SharedRegistration as Shared } from "@/lib/api";
import { dateTime } from "@/lib/format";
import { useLang } from "@/lib/lang";
import { trMsg } from "@/lib/messages";
import styles from "./Contest.module.css";
import d from "./RegistrationDetail.module.css";
import { Payment } from "./RegistrationDetail";

/** Багийн ахлагчийн хуваалцсан холбоосоор (нэвтрэхгүйгээр) бүртгэл, төлбөрийн мэдээллийг харуулна. */
export default function SharedRegistration({ slug }: { slug: string }) {
  const token = useSearchParams().get("t") ?? "";
  const { lang, t } = useLang();
  const [reg, setReg] = useState<Shared | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!token) return;
    let stale = false;
    api<Shared>(`/contest/team/${encodeURIComponent(token)}/`)
      .then((r) => !stale && setReg(r))
      .catch((e) => {
        if (stale) return;
        setError(e instanceof ApiError && e.status === 404 ? "Холбоос буруу эсвэл хүчингүй байна." : "Мэдээлэл ачаалж чадсангүй.");
      });
    return () => {
      stale = true;
    };
  }, [token]);

  if (!token || error) {
    return (
      <div className={styles.card}>
        <p>{trMsg(lang, error || "Холбоос буруу байна. Багийн ахлагчаасаа холбоосыг дахин авна уу.")}</p>
        <Link href={`/contest/${slug}`} className="btn btn-ghost" style={{ alignSelf: "flex-start" }}>
          {t("← Тэмцээний хуудас", "← Contest page")}
        </Link>
      </div>
    );
  }
  if (!reg) return <div className={styles.card}>{t("Ачаалж байна...", "Loading...")}</div>;

  const m = reg.materials;
  const tone = m.status === "approved" ? d.good : m.status === "rejected" ? d.serious : m.status === "submitted" ? d.info : d.warning;

  return (
    <>
      <div className={styles.card}>
        <Link href={`/contest/${slug}`} className={d.back}>
          ← {t(reg.contest, reg.contest_en)}
        </Link>
        <div className={styles.statusHead}>
          <div>
            <span className={styles.eyebrow}>{t("Багийн бүртгэл", "Team registration")}</span>
            <h1>«{reg.team_name}»</h1>
            <p className={styles.muted}>
              {reg.members.length} {t("гишүүн", "members")} · {t("Үзүүлбэр", "Performance")}{" "}
              {trMsg(lang, reg.performance_label)}
            </p>
          </div>
          <span className={`${d.badge} ${reg.status === "paid" ? d.good : d.warning}`}>{trMsg(lang, reg.status_label)}</span>
        </div>
        {reg.status === "cancelled" && <div className={d.alert}>{t("Энэ багийн бүртгэл цуцлагдсан байна.", "This team's registration has been cancelled.")}</div>}
      </div>

      {reg.status !== "cancelled" && <Payment reg={reg} />}

      <section className={styles.card} aria-labelledby="mat-title">
        <div className={styles.statusHead}>
          <h2 id="mat-title" className={styles.h2}>
            {t("Материал", "Materials")}
          </h2>
          <span className={`${d.badge} ${tone}`}>{trMsg(lang, m.status_label)}</span>
        </div>
        <p className={styles.muted}>
          {t(
            "Материалыг багийн ахлагч өөрийн бүртгэлээр нэвтэрч илгээнэ.",
            "The team leader submits the materials from their own account.",
          )}
          {m.deadline && (
            <>
              {" "}
              {t("Эцсийн хугацаа", "Deadline")}: <strong className={d.strong}>{dateTime(m.deadline)}</strong>
            </>
          )}
        </p>
      </section>
    </>
  );
}
