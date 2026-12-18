"use client";

import { useState } from "react";
import { a } from "@/components/admin/ui";
import { apiMessage } from "@/components/admin/useAdmin";
import { useAuth } from "@/lib/auth";
import type { ContestRules } from "@/lib/api";
import { groupLetter } from "@/lib/criteria";

const TEXTS = [
  { key: "lead", label: "Танилцуулга", rows: 3 },
  { key: "audience", label: "Хамрах хүрээ", rows: 2 },
  { key: "format_title", label: "Хэлбэр", rows: 1 },
  { key: "format_sub", label: "Хэлбэрийн тайлбар", rows: 1 },
  { key: "scoring_note", label: "Онооны тайлбар", rows: 2 },
  { key: "prize_note", label: "Шагналын тайлбар", rows: 1 },
  { key: "organizer", label: "Зохион байгуулагч", rows: 1 },
] as const;
type TextKey = (typeof TEXTS)[number]["key"];

type Form = Record<TextKey, string> & {
  requirements: string;
  /** Монгол удирдамжийн бүлэг, мөр, байртай ижил дараалалтай; хоосон = орчуулаагүй */
  criteria: { title: string; items: { name: string; description: string }[] }[];
  prizes: string[];
};

const split = (text: string, by: string) => text.split(by).map((s) => s.trim()).filter(Boolean);

/** Орчуулаагүй мөрд монгол текст нь хадгалагддаг тул ижил байвал хоосон гэж үзнэ. */
const own = (en: string | undefined, mn: string) => (en && en !== mn ? en : "");

function toForm(mn: ContestRules, en: ContestRules): Form {
  return {
    ...(Object.fromEntries(TEXTS.map(({ key }) => [key, en[key]])) as Record<TextKey, string>),
    requirements: en.requirements.join("\n"),
    criteria: mn.criteria.map((g, gi) => ({
      title: own(en.criteria[gi]?.title, g.title),
      items: g.items.map((it, ii) => ({
        name: own(en.criteria[gi]?.items[ii]?.name, it.name),
        description: own(en.criteria[gi]?.items[ii]?.description, it.description),
      })),
    })),
    prizes: mn.prizes.map((p) => (en.prizes.find((x) => x.place === p.place)?.extras ?? []).join(", ")),
  };
}

function toRules(form: Form, mn: ContestRules): ContestRules {
  const translated = form.criteria.some((g) => g.title.trim() || g.items.some((it) => it.name.trim() || it.description.trim()));
  return {
    ...(Object.fromEntries(TEXTS.map(({ key }) => [key, form[key]])) as Record<TextKey, string>),
    requirements: split(form.requirements, "\n"),
    // Нэргүй мөрийг backend хасдаг тул дараалал зөрөхөөс сэргийлж монгол нэрийг нь үлдээнэ.
    criteria: translated
      ? mn.criteria.map((g, gi) => ({
          title: form.criteria[gi].title.trim() || g.title,
          items: g.items.map((it, ii) => ({
            name: form.criteria[gi].items[ii].name.trim() || it.name,
            description: form.criteria[gi].items[ii].description.trim() || it.description,
            points: it.points,
          })),
        }))
      : [],
    prizes: mn.prizes.map((p, i) => ({ ...p, extras: split(form.prizes[i], ",") })),
  };
}

/** Удирдамжийн англи орчуулга. Шалгуур, шагналын мөр, оноо, дүнг монгол удирдамжаас авна — энд зөвхөн текст. */
export default function ContestRulesEnEditor({
  contestId,
  mn,
  en,
  onSaved,
}: {
  contestId: number;
  mn: ContestRules;
  en: ContestRules;
  onSaved: () => void;
}) {
  const { authApi } = useAuth();
  const [form, setForm] = useState<Form>(() => toForm(mn, en));
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const setGroup = (gi: number, patch: Partial<Form["criteria"][number]>) =>
    setForm({ ...form, criteria: form.criteria.map((g, j) => (j === gi ? { ...g, ...patch } : g)) });
  const setItem = (gi: number, ii: number, patch: Partial<{ name: string; description: string }>) =>
    setGroup(gi, { items: form.criteria[gi].items.map((it, j) => (j === ii ? { ...it, ...patch } : it)) });

  const save = async () => {
    setBusy(true);
    setMsg(null);
    try {
      await authApi(`/admin/contests/${contestId}/`, {
        method: "PATCH",
        body: JSON.stringify({ rules_en: toRules(form, mn) }),
      });
      setMsg({ ok: true, text: "Хадгалагдлаа. Сайтын англи хувилбарт харагдана." });
      onSaved();
    } catch (e) {
      setMsg({ ok: false, text: apiMessage(e) });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className={a.card} style={{ marginTop: 12 }}>
      <strong style={{ fontSize: "1.05rem" }}>Удирдамжийн англи орчуулга</strong>
      <p className={a.muted} style={{ fontSize: "0.85rem", margin: "6px 0 14px" }}>
        Хоосон үлдээсэн хэсэг сайтын англи хувилбарт монголоороо харагдана. Шалгуур, шагналын мөр, оноо, мөнгөн дүнг
        дээрх монгол удирдамжаас автоматаар авна.
      </p>
      <div className={a.form}>
        {TEXTS.map(({ key, label, rows }) => (
          <label key={key} className={rows > 1 ? a.wide : undefined}>
            {label} (англи)
            <textarea
              className={a.textarea}
              rows={rows}
              placeholder={mn[key]}
              value={form[key]}
              onChange={(e) => setForm({ ...form, [key]: e.target.value })}
            />
          </label>
        ))}
        <label className={a.wide}>
          Анхаарах зүйлс (англи) — мөр бүр нэг зүйл
          <textarea
            className={a.textarea}
            rows={4}
            placeholder={mn.requirements.join("\n")}
            value={form.requirements}
            onChange={(e) => setForm({ ...form, requirements: e.target.value })}
          />
        </label>
        {mn.criteria.map((g, gi) => (
          <div key={gi} className={a.wide}>
            <div className={a.toolbar}>
              <strong style={{ minWidth: 20 }}>{groupLetter(gi, "en")}</strong>
              <input
                className={a.input}
                aria-label={`Бүлгийн нэр (англи): ${g.title}`}
                placeholder={g.title}
                style={{ flex: "1 1 220px" }}
                value={form.criteria[gi].title}
                onChange={(e) => setGroup(gi, { title: e.target.value })}
              />
            </div>
            {g.items.map((it, ii) => (
              <div key={ii} className={a.toolbar}>
                <input
                  className={a.input}
                  aria-label={`Шалгуур (англи): ${it.name}`}
                  placeholder={it.name}
                  style={{ flex: "1 1 200px" }}
                  value={form.criteria[gi].items[ii].name}
                  onChange={(e) => setItem(gi, ii, { name: e.target.value })}
                />
                <input
                  className={a.input}
                  aria-label={`Юуг үнэлэх вэ (англи): ${it.name}`}
                  placeholder={it.description}
                  style={{ flex: "2 1 280px" }}
                  value={form.criteria[gi].items[ii].description}
                  onChange={(e) => setItem(gi, ii, { description: e.target.value })}
                />
              </div>
            ))}
          </div>
        ))}
        {mn.prizes.map((p, i) => (
          <label key={p.place}>
            {p.place}-р байрны нэмэлт шагнал (англи)
            <input
              className={a.input}
              placeholder={p.extras.join(", ")}
              value={form.prizes[i]}
              onChange={(e) => setForm({ ...form, prizes: form.prizes.map((x, j) => (j === i ? e.target.value : x)) })}
            />
          </label>
        ))}
        <div className={`${a.actions} ${a.wide}`}>
          <button type="button" className="btn btn-primary" onClick={save} disabled={busy}>
            Англи орчуулга хадгалах
          </button>
          {msg && <span className={msg.ok ? a.ok : a.error}>{msg.text}</span>}
        </div>
      </div>
    </div>
  );
}
