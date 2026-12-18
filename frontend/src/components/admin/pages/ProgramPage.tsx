"use client";

import { useState, type FormEvent } from "react";
import { a, Badge, Empty, PageHead } from "@/components/admin/ui";
import { apiMessage, useAdmin } from "@/components/admin/useAdmin";
import { useAuth } from "@/lib/auth";
import { useConfirm } from "@/components/ui/useConfirm";

type Item = {
  id: number;
  start_time: string;
  end_time: string | null;
  title: string;
  description: string;
  stage: string;
  title_en: string;
  description_en: string;
  stage_en: string;
  is_published: boolean;
};

const empty = {
  start_time: "", end_time: "", title: "", description: "", stage: "",
  title_en: "", description_en: "", stage_en: "", is_published: true,
};
const hm = (t: string | null) => (t ? t.slice(0, 5) : "");

export default function ProgramAdminPage() {
  const { authApi } = useAuth();
  const [ask, confirmDialog] = useConfirm();
  const list = useAdmin<Item[]>("/admin/program/");
  const [editing, setEditing] = useState<number | "new" | null>(null);
  const [form, setForm] = useState(empty);
  const [error, setError] = useState("");

  const startEdit = (item: Item | null) => {
    setError("");
    setEditing(item ? item.id : "new");
    setForm(
      item
        ? { ...item, start_time: hm(item.start_time), end_time: hm(item.end_time) }
        : empty,
    );
  };

  const save = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await authApi(editing === "new" ? "/admin/program/" : `/admin/program/${editing}/`, {
        method: editing === "new" ? "POST" : "PATCH",
        body: JSON.stringify({ ...form, end_time: form.end_time || null }),
      });
      setEditing(null);
      list.reload();
    } catch (err) {
      setError(apiMessage(err));
    }
  };

  const remove = async (item: Item) => {
    if (!(await ask({ title: "Хөтөлбөр устгах уу?", message: `«${item.title}»`, confirmLabel: "Устгах" }))) return;
    try {
      await authApi(`/admin/program/${item.id}/`, { method: "DELETE" });
      list.reload();
    } catch (err) {
      setError(apiMessage(err));
    }
  };

  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: e.target.value });

  return (
    <>
      {confirmDialog}
      <PageHead title="Хөтөлбөр" sub="Өдөрлөгийн цагийн хуваарь (12:00 – 18:00)">
        <button type="button" className="btn btn-primary" onClick={() => startEdit(null)}>
          + Хөтөлбөр нэмэх
        </button>
      </PageHead>

      {editing !== null && (
        <form className={a.card} onSubmit={save} style={{ marginBottom: 16 }}>
          <div className={a.form}>
            <label>
              Эхлэх
              <input className={a.input} type="time" value={form.start_time} onChange={set("start_time")} required />
            </label>
            <label>
              Дуусах
              <input className={a.input} type="time" value={form.end_time ?? ""} onChange={set("end_time")} />
            </label>
            <label>
              Гарчиг
              <input className={a.input} value={form.title} onChange={set("title")} required />
            </label>
            <label>
              Тайз / Байршил
              <input className={a.input} value={form.stage} onChange={set("stage")} />
            </label>
            <label className={a.wide}>
              Тайлбар
              <input className={a.input} value={form.description} onChange={set("description")} />
            </label>
            <label>
              Гарчиг (англи)
              <input className={a.input} value={form.title_en} onChange={set("title_en")} placeholder={form.title} />
            </label>
            <label>
              Тайз / Байршил (англи)
              <input className={a.input} value={form.stage_en} onChange={set("stage_en")} placeholder={form.stage} />
            </label>
            <label className={a.wide}>
              Тайлбар (англи) <span className={a.hint}>(хоосон бол монголоороо харагдана)</span>
              <input className={a.input} value={form.description_en} onChange={set("description_en")} placeholder={form.description} />
            </label>
            <label className={a.check}>
              <input
                type="checkbox"
                checked={form.is_published}
                onChange={(e) => setForm({ ...form, is_published: e.target.checked })}
              />
              Сайтад харуулах
            </label>
            <div className={a.actions}>
              <button type="submit" className="btn btn-primary">
                Хадгалах
              </button>
              <button type="button" className="btn btn-ghost" onClick={() => setEditing(null)}>
                Болих
              </button>
            </div>
          </div>
        </form>
      )}
      {error && <p className={a.error}>{error}</p>}

      <div className={a.tableWrap}>
        <table className={a.table}>
          <thead>
            <tr>
              <th>Цаг</th>
              <th>Гарчиг</th>
              <th>Тайз</th>
              <th>Төлөв</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {list.data?.map((item) => (
              <tr key={item.id}>
                <td className={`${a.nowrap} ${a.mono}`}>
                  {hm(item.start_time)}
                  {item.end_time && ` – ${hm(item.end_time)}`}
                </td>
                <td>
                  <strong>{item.title}</strong>
                  {item.description && <div className={a.muted}>{item.description}</div>}
                </td>
                <td>{item.stage || "—"}</td>
                <td>
                  <Badge status={item.is_published ? "paid" : "cancelled"} label={item.is_published ? "Нийтэлсэн" : "Нуусан"} />
                </td>
                <td>
                  <div className={a.actions}>
                    <button type="button" className={`btn btn-ghost ${a.small}`} onClick={() => startEdit(item)}>
                      Засах
                    </button>
                    <button type="button" className={`btn btn-ghost ${a.small}`} onClick={() => remove(item)}>
                      Устгах
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {list.data?.length === 0 && <Empty>Хөтөлбөр оруулаагүй байна.</Empty>}
      </div>
    </>
  );
}
