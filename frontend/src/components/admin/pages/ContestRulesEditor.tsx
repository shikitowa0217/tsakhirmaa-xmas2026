"use client";

import { useState } from "react";
import { a } from "@/components/admin/ui";
import { apiMessage } from "@/components/admin/useAdmin";
import { useAuth } from "@/lib/auth";
import type { ContestRules } from "@/lib/api";
import { groupLetter, groupPoints, totalPoints } from "@/lib/criteria";

type PrizeRow = { place: string; amount: string; extras: string };
type ItemRow = { name: string; description: string; points: string };
type GroupRow = { title: string; items: ItemRow[] };

type Form = Omit<ContestRules, "requirements" | "criteria" | "prizes"> & {
  requirements: string;
  criteria: GroupRow[];
  prizes: PrizeRow[];
};

const emptyItem = (): ItemRow => ({ name: "", description: "", points: "" });

const lines = (text: string) =>
  text
    .split("\n")
    .map((l) => l.trim())
    .filter(Boolean);

function toForm(rules: ContestRules): Form {
  return {
    ...rules,
    requirements: rules.requirements.join("\n"),
    criteria: rules.criteria.map((g) => ({
      title: g.title,
      items: g.items.map((it) => ({ name: it.name, description: it.description, points: it.points ? String(it.points) : "" })),
    })),
    prizes: rules.prizes.map((p) => ({ place: String(p.place), amount: String(p.amount), extras: p.extras.join(", ") })),
  };
}

function toRules(form: Form): ContestRules {
  return {
    ...form,
    requirements: lines(form.requirements),
    criteria: form.criteria.map((g) => ({
      title: g.title.trim(),
      items: g.items
        .filter((it) => it.name.trim())
        .map((it) => ({ name: it.name.trim(), description: it.description.trim(), points: Number(it.points || 0) })),
    })),
    prizes: form.prizes
      .filter((p) => p.place !== "")
      .map((p) => ({
        place: Number(p.place),
        amount: Number(p.amount || 0),
        extras: p.extras
          .split(",")
          .map((e) => e.trim())
          .filter(Boolean),
      })),
  };
}

/** Сайтын «Тэмцээний удирдамж» хэсгийн текст, шалгуур, шагналыг засна. */
export default function ContestRulesEditor({
  contestId,
  rules,
  onSaved,
}: {
  contestId: number;
  rules: ContestRules;
  onSaved: () => void;
}) {
  const { authApi } = useAuth();
  const [form, setForm] = useState<Form>(() => toForm(rules));
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const text = (key: keyof Omit<Form, "prizes" | "criteria">) => ({
    value: form[key],
    onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setForm({ ...form, [key]: e.target.value }),
  });
  const setPrize = (i: number, patch: Partial<PrizeRow>) =>
    setForm({ ...form, prizes: form.prizes.map((p, j) => (j === i ? { ...p, ...patch } : p)) });

  const setGroups = (criteria: GroupRow[]) => setForm({ ...form, criteria });
  const setGroup = (gi: number, patch: Partial<GroupRow>) =>
    setGroups(form.criteria.map((g, j) => (j === gi ? { ...g, ...patch } : g)));
  const setItem = (gi: number, ii: number, patch: Partial<ItemRow>) =>
    setGroup(gi, { items: form.criteria[gi].items.map((it, j) => (j === ii ? { ...it, ...patch } : it)) });

  const send = async (payload: Partial<ContestRules>) => {
    setBusy(true);
    setMsg(null);
    try {
      const saved = await authApi<{ rules: ContestRules }>(`/admin/contests/${contestId}/`, {
        method: "PATCH",
        body: JSON.stringify({ rules: payload }),
      });
      setForm(toForm(saved.rules));
      setMsg({ ok: true, text: "Хадгалагдлаа. Сайтын тэмцээний хуудсанд шууд харагдана." });
      onSaved();
    } catch (e) {
      setMsg({ ok: false, text: apiMessage(e) });
    } finally {
      setBusy(false);
    }
  };

  const nextPlace = Math.max(0, ...form.prizes.map((p) => Number(p.place) || 0)) + 1;

  return (
    <div className={a.card} style={{ marginTop: 12 }}>
      <div className={a.meterRow} style={{ marginBottom: 6 }}>
        <strong style={{ fontSize: "1.05rem" }}>Тэмцээний удирдамж</strong>
      </div>
      <p className={a.muted} style={{ fontSize: "0.85rem", marginBottom: 14 }}>
        Тэмцээний хуудасны «Тэмцээний удирдамж» хэсэг — агуулга зөвхөн эндээс. Хоосон үлдээсэн хэсэг сайтад
        харагдахгүй. Тод үсгээр харуулах хэсгийг <code>**ингэж**</code> бичнэ.
        Огноо, хураамж, багийн тоо дээрх тохиргооноос, үзүүлбэрийн хугацаа (3–7 гишүүн → 2–6 мин) бүртгэлийн журмаас
        автоматаар харагдана.
      </p>
      <div className={a.form}>
        <label className={a.wide}>
          Танилцуулга
          <textarea className={a.textarea} rows={3} {...text("lead")} />
        </label>
        <label className={a.wide}>
          Хамрах хүрээ
          <textarea className={a.textarea} rows={2} {...text("audience")} />
        </label>
        <label>
          Хэлбэр
          <input className={a.input} {...text("format_title")} />
        </label>
        <label>
          Хэлбэрийн тайлбар
          <input className={a.input} {...text("format_sub")} />
        </label>
        <label className={a.wide}>
          Анхаарах зүйлс
          <span className={a.hint}>
            Мөр бүр нэг зүйл. «Материал байршуулах» мөр (файлын нэрс, хугацаатай) автоматаар нэмэгдэнэ.
          </span>
          <textarea className={a.textarea} rows={4} {...text("requirements")} />
        </label>
        <div className={a.wide}>
          <strong>Шүүлтийн шалгуур</strong>
          <div className={a.hint} style={{ margin: "4px 0 10px" }}>
            Бүлэг (А, Б …) бүрт шалгуур, юуг үнэлэх, оноог оруулна. Бүлгийн болон нийт оноо автоматаар нийлнэ.
            Дугаар бүлэг дамжин үргэлжилнэ. Нэргүй мөр хадгалагдахгүй.
          </div>
          {form.criteria.map((g, gi) => (
            <div key={gi} className={a.card} style={{ marginBottom: 10, padding: 12 }}>
              <div className={a.toolbar}>
                <strong style={{ minWidth: 20 }}>{groupLetter(gi)}</strong>
                <input
                  className={a.input}
                  aria-label="Бүлгийн нэр"
                  placeholder="Бүлгийн нэр (ж: Хувцас)"
                  style={{ flex: "1 1 220px" }}
                  value={g.title}
                  onChange={(e) => setGroup(gi, { title: e.target.value })}
                />
                <span className={a.muted}>{groupPoints(g)} оноо</span>
                <button
                  type="button"
                  className={`btn btn-ghost ${a.small}`}
                  onClick={() => setGroups(form.criteria.filter((_, j) => j !== gi))}
                >
                  Бүлэг хасах
                </button>
              </div>
              {g.items.map((it, ii) => (
                <div key={ii} className={a.toolbar}>
                  <input
                    className={a.input}
                    aria-label="Шалгуур"
                    placeholder="Шалгуур"
                    style={{ flex: "1 1 200px" }}
                    value={it.name}
                    onChange={(e) => setItem(gi, ii, { name: e.target.value })}
                  />
                  <input
                    className={a.input}
                    aria-label="Юуг үнэлэх вэ"
                    placeholder="Юуг үнэлэх вэ"
                    style={{ flex: "2 1 280px" }}
                    value={it.description}
                    onChange={(e) => setItem(gi, ii, { description: e.target.value })}
                  />
                  <input
                    className={a.input}
                    type="number"
                    min={0}
                    max={1000}
                    aria-label="Оноо"
                    placeholder="Оноо"
                    style={{ width: 90 }}
                    value={it.points}
                    onChange={(e) => setItem(gi, ii, { points: e.target.value })}
                  />
                  <button
                    type="button"
                    className={`btn btn-ghost ${a.small}`}
                    onClick={() => setGroup(gi, { items: g.items.filter((_, j) => j !== ii) })}
                  >
                    Хасах
                  </button>
                </div>
              ))}
              <button
                type="button"
                className={`btn btn-ghost ${a.small}`}
                onClick={() => setGroup(gi, { items: [...g.items, emptyItem()] })}
              >
                + Шалгуур нэмэх
              </button>
            </div>
          ))}
          <div className={a.toolbar}>
            <button
              type="button"
              className={`btn btn-ghost ${a.small}`}
              disabled={form.criteria.length >= 10}
              onClick={() => setGroups([...form.criteria, { title: "", items: [emptyItem()] }])}
            >
              + Бүлэг нэмэх
            </button>
            {form.criteria.length > 0 && <strong>Нийт: {totalPoints(form.criteria)} оноо</strong>}
          </div>
        </div>
        <label className={a.wide}>
          Онооны тайлбар
          <textarea className={a.textarea} rows={2} {...text("scoring_note")} />
        </label>

        <div className={a.wide}>
          <div className={a.hint} style={{ marginBottom: 8 }}>
            Шагнал — нэмэлт шагналыг таслалаар тусгаарлана (ж: Цом, Өргөмжлөл). Мөнгөн шагналгүй бол 0.
          </div>
          {form.prizes.map((p, i) => (
            <div key={i} className={a.toolbar}>
              <input
                className={a.input}
                type="number"
                min={1}
                max={10}
                aria-label="Байр"
                style={{ width: 80 }}
                value={p.place}
                onChange={(e) => setPrize(i, { place: e.target.value })}
              />
              <span className={a.muted}>-р байр</span>
              <input
                className={a.input}
                type="number"
                min={0}
                step={50000}
                aria-label="Мөнгөн шагнал (₮)"
                style={{ width: 150 }}
                value={p.amount}
                onChange={(e) => setPrize(i, { amount: e.target.value })}
              />
              <span className={a.muted}>₮</span>
              <input
                className={a.input}
                aria-label="Нэмэлт шагнал"
                style={{ flex: "1 1 220px" }}
                value={p.extras}
                onChange={(e) => setPrize(i, { extras: e.target.value })}
              />
              <button
                type="button"
                className={`btn btn-ghost ${a.small}`}
                onClick={() => setForm({ ...form, prizes: form.prizes.filter((_, j) => j !== i) })}
              >
                Хасах
              </button>
            </div>
          ))}
          <button
            type="button"
            className={`btn btn-ghost ${a.small}`}
            disabled={nextPlace > 10}
            onClick={() => setForm({ ...form, prizes: [...form.prizes, { place: String(nextPlace), amount: "0", extras: "" }] })}
          >
            + Шагнал нэмэх
          </button>
        </div>

        <label className={a.wide}>
          Шагналын тайлбар
          <input className={a.input} {...text("prize_note")} />
        </label>
        <label className={a.wide}>
          Зохион байгуулагч
          <input className={a.input} {...text("organizer")} />
        </label>

        <div className={`${a.actions} ${a.wide}`}>
          <button type="button" className="btn btn-primary" onClick={() => send(toRules(form))} disabled={busy}>
            Удирдамж хадгалах
          </button>
          {msg && <span className={msg.ok ? a.ok : a.error}>{msg.text}</span>}
        </div>
      </div>
    </div>
  );
}
