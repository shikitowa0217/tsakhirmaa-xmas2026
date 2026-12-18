"use client";

import { useState } from "react";
import { a } from "@/components/admin/ui";
import { apiMessage } from "@/components/admin/useAdmin";
import { useAuth } from "@/lib/auth";
import type { FileType, MaterialSlot } from "@/lib/api";
import { FILE_TYPE_LABELS, FILE_TYPES } from "@/lib/materials";

/** Backend MAX_MB — nginx 200MB-д нэг файл багтана. */
const MAX_MB = 195;
const MAX_SLOTS = 10;

type Row = { key?: string; label: string; label_en: string; types: FileType[]; max_mb: string };

const toRows = (slots: MaterialSlot[]): Row[] =>
  slots.map((s) => ({ key: s.key, label: s.label, label_en: s.label_en ?? "", types: s.types, max_mb: String(s.max_mb) }));

/** Оролцогчоос авах файлууд: нэр, төрөл, дээд хэмжээ. */
export default function ContestMaterialsEditor({
  contestId,
  slots,
  onSaved,
}: {
  contestId: number;
  slots: MaterialSlot[];
  onSaved: () => void;
}) {
  const { authApi } = useAuth();
  const [rows, setRows] = useState<Row[]>(() => toRows(slots));
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const setRow = (i: number, patch: Partial<Row>) => setRows(rows.map((r, j) => (j === i ? { ...r, ...patch } : r)));
  const toggleType = (i: number, t: FileType) => {
    const types = rows[i].types.includes(t) ? rows[i].types.filter((x) => x !== t) : [...rows[i].types, t];
    setRow(i, { types: FILE_TYPES.filter((x) => types.includes(x)) });
  };

  const save = async () => {
    setBusy(true);
    setMsg(null);
    try {
      const saved = await authApi<{ material_slots: MaterialSlot[] }>(`/admin/contests/${contestId}/`, {
        method: "PATCH",
        body: JSON.stringify({
          material_slots: rows.map((r) => ({ key: r.key, label: r.label, label_en: r.label_en, types: r.types, max_mb: Number(r.max_mb) })),
        }),
      });
      setRows(toRows(saved.material_slots));
      setMsg({ ok: true, text: "Хадгалагдлаа. Оролцогчдын «Бүртгэл» хуудсанд шууд харагдана." });
      onSaved();
    } catch (e) {
      setMsg({ ok: false, text: apiMessage(e) });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className={a.card} style={{ marginTop: 12 }}>
      <div className={a.meterRow} style={{ marginBottom: 6 }}>
        <strong style={{ fontSize: "1.05rem" }}>Материалын файлууд</strong>
      </div>
      <p className={a.muted} style={{ fontSize: "0.85rem", marginBottom: 14 }}>
        Баг бүрээс авах файлууд (ж: Үзүүлбэрийн ая, Зохиол, Бичлэг). Хэсэг бүрт нэг файл илгээнэ — дахин илгээвэл
        солигдоно. Нэг файл {MAX_MB}MB хүртэл. Хэсгийг хассан ч өмнө илгээсэн файл нь бүртгэл дээр хадгалагдсан хэвээр.
      </p>
      <div className={a.form}>
        <div className={a.wide}>
          {rows.map((r, i) => (
            <div key={r.key ?? `new-${i}`} className={a.toolbar} style={{ flexWrap: "wrap" }}>
              <input
                className={a.input}
                aria-label="Файлын нэр"
                placeholder="Файлын нэр (ж: Зохиол)"
                style={{ flex: "1 1 200px" }}
                value={r.label}
                onChange={(e) => setRow(i, { label: e.target.value })}
              />
              <input
                className={a.input}
                aria-label="Файлын нэр (англи)"
                placeholder="Англи нэр (ж: Script)"
                style={{ flex: "1 1 180px" }}
                value={r.label_en}
                onChange={(e) => setRow(i, { label_en: e.target.value })}
              />
              {FILE_TYPES.map((t) => (
                <label key={t} style={{ display: "inline-flex", alignItems: "center", gap: 4, flexDirection: "row" }}>
                  <input type="checkbox" checked={r.types.includes(t)} onChange={() => toggleType(i, t)} />
                  {FILE_TYPE_LABELS[t]}
                </label>
              ))}
              <input
                className={a.input}
                type="number"
                min={1}
                max={MAX_MB}
                aria-label="Дээд хэмжээ (MB)"
                style={{ width: 90 }}
                value={r.max_mb}
                onChange={(e) => setRow(i, { max_mb: e.target.value })}
              />
              <span className={a.muted}>MB</span>
              <button
                type="button"
                className={`btn btn-ghost ${a.small}`}
                onClick={() => setRows(rows.filter((_, j) => j !== i))}
              >
                Хасах
              </button>
            </div>
          ))}
          <button
            type="button"
            className={`btn btn-ghost ${a.small}`}
            disabled={rows.length >= MAX_SLOTS}
            onClick={() => setRows([...rows, { label: "", label_en: "", types: ["document"], max_mb: "10" }])}
          >
            + Файл нэмэх
          </button>
        </div>

        <div className={`${a.actions} ${a.wide}`}>
          <button type="button" className="btn btn-primary" onClick={save} disabled={busy}>
            Файлын тохиргоо хадгалах
          </button>
          {msg && <span className={msg.ok ? a.ok : a.error}>{msg.text}</span>}
        </div>
      </div>
    </div>
  );
}
