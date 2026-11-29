"use client";

import { useState } from "react";
import { a } from "@/components/admin/ui";
import { apiMessage } from "@/components/admin/useAdmin";
import { useAuth } from "@/lib/auth";
import type { ContestRules } from "@/lib/api";
import { useConfirm } from "@/components/ui/useConfirm";

type PrizeRow = { place: string; amount: string; extras: string };

type Form = Omit<ContestRules, "requirements" | "criteria" | "prizes"> & {
  requirements: string;
  criteria: string;
  prizes: PrizeRow[];
};

const lines = (text: string) =>
  text
    .split("\n")
    .map((l) => l.trim())
    .filter(Boolean);

function toForm(rules: ContestRules): Form {
  return {
    ...rules,
    requirements: rules.requirements.join("\n"),
    criteria: rules.criteria.join("\n"),
    prizes: rules.prizes.map((p) => ({ place: String(p.place), amount: String(p.amount), extras: p.extras.join(", ") })),
  };
}

function toRules(form: Form): ContestRules {
  return {
    ...form,
    requirements: lines(form.requirements),
    criteria: lines(form.criteria),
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
  const [ask, confirmDialog] = useConfirm();
  const [form, setForm] = useState<Form>(() => toForm(rules));
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const text = (key: keyof Omit<Form, "prizes">) => ({
    value: form[key],
    onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setForm({ ...form, [key]: e.target.value }),
  });
  const setPrize = (i: number, patch: Partial<PrizeRow>) =>
    setForm({ ...form, prizes: form.prizes.map((p, j) => (j === i ? { ...p, ...patch } : p)) });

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

  const reset = async () => {
    const ok = await ask({
      title: "Анхны удирдамж руу сэргээх үү?",
      message: "Энд хийсэн бүх засвар устаж, анхны удирдамжийн текст сэргээгдэнэ.",
      confirmLabel: "Сэргээх",
    });
    if (ok) await send({});
  };

  const nextPlace = Math.max(0, ...form.prizes.map((p) => Number(p.place) || 0)) + 1;

  return (
    <div className={a.card} style={{ marginTop: 12 }}>
      <div className={a.meterRow} style={{ marginBottom: 6 }}>
        <strong style={{ fontSize: "1.05rem" }}>Тэмцээний удирдамж</strong>
      </div>
      <p className={a.muted} style={{ fontSize: "0.85rem", marginBottom: 14 }}>
        Тэмцээний хуудасны «Тэмцээний удирдамж» хэсэг. Тод үсгээр харуулах хэсгийг <code>**ингэж**</code> бичнэ.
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
          <input className={a.input} placeholder="Нэг шаттай" {...text("format_title")} />
        </label>
        <label>
          Хэлбэрийн тайлбар
          <input className={a.input} placeholder="тайзны үзүүлбэр" {...text("format_sub")} />
        </label>
        <label className={a.wide}>
          Анхаарах зүйлс
          <span className={a.hint}>
            Мөр бүр нэг зүйл. «Ая, зохиол байршуулах» мөр хугацаатайгаа автоматаар нэмэгдэнэ.
          </span>
          <textarea className={a.textarea} rows={4} {...text("requirements")} />
        </label>
        <label className={a.wide}>
          Шүүлтийн шалгуур
          <span className={a.hint}>Мөр бүр нэг шалгуур — сайтад дугаарлагдаж харагдана.</span>
          <textarea className={a.textarea} rows={7} {...text("criteria")} />
        </label>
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
                placeholder="Цом, Өргөмжлөл, Гарын бэлэг"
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
          <button type="button" className="btn btn-ghost" onClick={reset} disabled={busy}>
            Анхны утгаар сэргээх
          </button>
          {msg && <span className={msg.ok ? a.ok : a.error}>{msg.text}</span>}
        </div>
      </div>
      {confirmDialog}
    </div>
  );
}
