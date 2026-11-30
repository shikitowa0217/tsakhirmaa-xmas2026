"use client";

import Link from "next/link";
import { useState, type ReactNode } from "react";
import { Badge } from "@/components/admin/ui";
import { apiMessage, useAdmin } from "@/components/admin/useAdmin";
import { useAuth } from "@/lib/auth";
import { downloadMaterial } from "@/lib/download";
import { img } from "@/lib/event";
import { dateTime } from "@/lib/format";
import s from "./ContestDesk.module.css";

/*
 * Тэмцээний бүртгэл хариуцагчийн хялбар самбар.
 * Админ болон «Тэмцээн хариуцагч» эрхтэй хүн харна. Төлбөрийн гүйлгээ, хуулга энд харагдахгүй.
 */

type Member = { name: string; character: string; fandom: string };

type Registration = {
  id: number;
  contest_name: string;
  team_name: string;
  member_count: number;
  performance_label: string;
  members: Member[];
  contact_phone: string;
  contact_email: string;
  payment_code: string;
  status: "pending" | "paid" | "cancelled";
  status_label: string;
  amount_due: number;
  paid_amount: number;
  covered_members: number;
  materials_status: "none" | "submitted" | "approved" | "rejected";
  materials_status_label: string;
  materials_note: string;
  materials_submitted_at: string | null;
  has_audio: boolean;
  has_script: boolean;
  created_at: string;
};

type Summary = {
  teams: number;
  max_teams: number | null;
  members: number;
  paid: number;
  materials_none: number;
  materials_review: number;
  materials_approved: number;
  materials_rejected: number;
};

const MATERIAL_TONE: Record<Registration["materials_status"], string> = {
  none: "cancelled",
  submitted: "pending",
  approved: "paid",
  rejected: "review",
};

const FILTERS: { key: string; label: string; test: (r: Registration) => boolean }[] = [
  { key: "all", label: "Бүгд", test: () => true },
  { key: "review", label: "Шалгах ая, зохиол", test: (r) => r.materials_status === "submitted" },
  { key: "missing", label: "Ая, зохиол дутуу", test: (r) => r.materials_status === "none" || r.materials_status === "rejected" },
  { key: "unpaid", label: "Төлбөр дутуу", test: (r) => r.status !== "paid" },
];

export default function ContestDesk() {
  const { user, ready, openAuth, logout } = useAuth();

  if (!ready) return <div className={s.gate}>Ачаалж байна...</div>;

  const allowed = user && (user.is_staff || user.is_contest_manager);
  if (!allowed) {
    return (
      <div className={s.gate}>
        <div>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={img("badge.webp")} alt="" width={72} height={72} />
          <h1>Тэмцээний бүртгэл</h1>
          <p className={s.muted}>
            {user
              ? "Танд энэ хэсэгт хандах эрх байхгүй байна. Зохион байгуулагчаас «Тэмцээн хариуцагч» эрх авна уу."
              : "Тэмцээн хариуцагчийн бүртгэлээрээ нэвтэрнэ үү."}
          </p>
          {user ? (
            <button type="button" className="btn btn-ghost" onClick={logout}>
              Өөр бүртгэлээр нэвтрэх
            </button>
          ) : (
            <button type="button" className="btn btn-primary" onClick={() => openAuth("login")}>
              Нэвтрэх
            </button>
          )}
          <Link href="/" className={s.muted}>
            ← Сайт руу буцах
          </Link>
        </div>
      </div>
    );
  }

  return <Board />;
}

/** authFetch-ээр жижиг файл (xlsx) татаж хадгална. Том файлд lib/download.ts-ийг ашигла. */
async function saveFile(res: Response, fallback: string) {
  const match = /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(res.headers.get("Content-Disposition") ?? "");
  const url = URL.createObjectURL(await res.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = match ? decodeURIComponent(match[1]) : fallback;
  link.click();
  URL.revokeObjectURL(url);
}

function Board() {
  const { user, authFetch, logout } = useAuth();
  const data = useAdmin<{ summary: Summary; results: Registration[] }>("/contest/desk/registrations/");
  const [filter, setFilter] = useState("all");
  const [q, setQ] = useState("");
  const [error, setError] = useState("");

  const exportXlsx = async () => {
    setError("");
    try {
      await saveFile(await authFetch("/contest/desk/export/"), "cosplay-burtgel.xlsx");
    } catch (e) {
      setError(apiMessage(e));
    }
  };

  const regs = data.data?.results ?? [];
  const sum = data.data?.summary;
  const term = q.trim().toLowerCase();
  const active = FILTERS.find((f) => f.key === filter) ?? FILTERS[0];
  const shown = regs.filter(
    (r) =>
      active.test(r) &&
      (!term ||
        [r.team_name, r.payment_code, r.contact_phone, r.contact_email, ...r.members.flatMap((m) => [m.name, m.character])]
          .join(" ")
          .toLowerCase()
          .includes(term)),
  );

  return (
    <div className={s.page}>
      <header className={s.top}>
        <div className={s.brand}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={img("badge.webp")} alt="" width={40} height={40} />
          <div>
            <h1>Тэмцээний бүртгэл</h1>
            <span>{user?.full_name || user?.email}</span>
          </div>
        </div>
        <div className={s.topActions}>
          <button type="button" className="btn btn-primary" onClick={exportXlsx}>
            Excel татах
          </button>
          <button type="button" className="btn btn-ghost" onClick={logout}>
            Гарах
          </button>
        </div>
      </header>

      {sum && (
        <div className={s.stats}>
          <Stat label="Бүртгүүлсэн баг" value={sum.max_teams ? `${sum.teams} / ${sum.max_teams}` : sum.teams} sub={`${sum.members} оролцогч`} />
          <Stat label="Төлбөр баталгаажсан" value={`${sum.paid} / ${sum.teams}`} sub="баг" />
          <Stat
            label="Шалгах ая, зохиол"
            value={sum.materials_review}
            sub={sum.materials_review ? "таны хариуг хүлээж байна" : "шалгах зүйлгүй"}
            alert={sum.materials_review > 0}
          />
          <Stat label="Ая, зохиол батлагдсан" value={`${sum.materials_approved} / ${sum.teams}`} sub="баг" />
        </div>
      )}

      <div className={s.toolbar}>
        <div className={s.chips} role="tablist" aria-label="Шүүлтүүр">
          {FILTERS.map((f) => (
            <button
              key={f.key}
              type="button"
              role="tab"
              aria-selected={filter === f.key}
              className={filter === f.key ? s.chipActive : s.chip}
              onClick={() => setFilter(f.key)}
            >
              {f.label}
              <span>{regs.filter(f.test).length}</span>
            </button>
          ))}
        </div>
        <input
          className={s.search}
          type="search"
          placeholder="Баг, гишүүн, утас, код хайх..."
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
      </div>

      {(error || data.error) && <p className={s.error}>{error || data.error}</p>}
      {data.loading && !data.data && <p className={s.muted}>Ачаалж байна...</p>}
      {data.data && shown.length === 0 && <p className={s.empty}>Энд харуулах баг алга.</p>}

      <div className={s.list}>
        {shown.map((r) => (
          <TeamCard key={r.id} reg={r} index={regs.indexOf(r) + 1} onChange={data.reload} />
        ))}
      </div>
    </div>
  );
}

function Stat({ label, value, sub, alert }: { label: string; value: ReactNode; sub: string; alert?: boolean }) {
  return (
    <div className={`${s.stat} ${alert ? s.statAlert : ""}`}>
      <span>{label}</span>
      <strong>{value}</strong>
      <small>{sub}</small>
    </div>
  );
}

function TeamCard({ reg, index, onChange }: { reg: Registration; index: number; onChange: () => void }) {
  const paid = reg.status === "paid";
  return (
    <details className={s.card}>
      <summary className={s.cardHead}>
        <span className={s.num}>{index}</span>
        <div className={s.team}>
          <h2>{reg.team_name}</h2>
          <p>
            {reg.member_count} гишүүн · {reg.performance_label} · код <b>{reg.payment_code}</b>
          </p>
        </div>
        <div className={s.badges}>
          <Badge
            status={paid ? "paid" : "pending"}
            label={paid ? "Төлбөр ✓" : `Төлбөр ${reg.covered_members}/${reg.member_count}`}
          />
          <Badge status={MATERIAL_TONE[reg.materials_status]} label={reg.materials_status_label} />
        </div>
        <span className={s.chevron} aria-hidden="true" />
      </summary>

      <div className={s.body}>
        <div className={s.contact}>
          <a href={`tel:${reg.contact_phone}`}>☎ {reg.contact_phone}</a>
          <a href={`mailto:${reg.contact_email}`}>✉ {reg.contact_email}</a>
          <span className={s.muted}>Бүртгүүлсэн: {dateTime(reg.created_at)}</span>
        </div>

        <h3>Гишүүд</h3>
        <ol className={s.members}>
          {reg.members.map((m, i) => (
            <li key={i}>
              <strong>{m.name}</strong>
              <span>
                {m.character} <em>· {m.fandom}</em>
              </span>
            </li>
          ))}
        </ol>

        <Materials reg={reg} onChange={onChange} />
      </div>
    </details>
  );
}

function Materials({ reg, onChange }: { reg: Registration; onChange: () => void }) {
  const { authApi } = useAuth();
  const [note, setNote] = useState(reg.materials_note);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const download = async (kind: "audio" | "script") => {
    setError("");
    try {
      await downloadMaterial(authApi, reg.id, kind);
    } catch (e) {
      setError(apiMessage(e));
    }
  };

  const review = async (status: "approved" | "rejected") => {
    if (status === "rejected" && !note.trim()) {
      setError("Юуг засах шаардлагатайг тайлбарт бичнэ үү.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      await authApi(`/contest/desk/registrations/${reg.id}/review/`, {
        method: "POST",
        body: JSON.stringify({ status, note }),
      });
      onChange();
    } catch (e) {
      setError(apiMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const hasFiles = reg.has_audio || reg.has_script;

  return (
    <div className={s.materials}>
      <h3>Ая, зохиол</h3>
      {!hasFiles ? (
        <p className={s.muted}>Баг ая, зохиолоо хараахан байршуулаагүй байна.</p>
      ) : (
        <>
          <p className={s.muted}>
            {reg.materials_submitted_at ? `Илгээсэн: ${dateTime(reg.materials_submitted_at)}` : ""}
          </p>
          <div className={s.row}>
            {reg.has_audio && (
              <button type="button" className="btn btn-ghost" onClick={() => download("audio")}>
                Ая / бичлэг татах
              </button>
            )}
            {reg.has_script && (
              <button type="button" className="btn btn-ghost" onClick={() => download("script")}>
                Зохиол татах
              </button>
            )}
          </div>
          <label className={s.noteField}>
            <span>Багт өгөх тайлбар (буцаахад заавал — багийн имэйл, утас руу илгээгдэнэ)</span>
            <textarea rows={2} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Жишээ: Ая 3 минутаас урт байна" />
          </label>
          <div className={s.row}>
            <button type="button" className="btn btn-primary" disabled={busy} onClick={() => review("approved")}>
              ✓ Батлах
            </button>
            <button type="button" className="btn btn-ghost" disabled={busy} onClick={() => review("rejected")}>
              Засуулахаар буцаах
            </button>
          </div>
        </>
      )}
      {error && <p className={s.error}>{error}</p>}
    </div>
  );
}
