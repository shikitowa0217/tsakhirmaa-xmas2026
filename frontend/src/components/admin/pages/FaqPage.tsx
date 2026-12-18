"use client";

import { useState, type FormEvent } from "react";
import { a, Badge, Empty, PageHead } from "@/components/admin/ui";
import { apiMessage, useAdmin } from "@/components/admin/useAdmin";
import { useAuth } from "@/lib/auth";
import { useConfirm } from "@/components/ui/useConfirm";

type Item = { id: number; question: string; answer: string; question_en: string; answer_en: string; position: number; is_published: boolean };
const empty = { question: "", answer: "", question_en: "", answer_en: "", position: 0, is_published: true };

export default function FaqPage() {
  const { authApi } = useAuth();
  const [ask, confirmDialog] = useConfirm();
  const list = useAdmin<Item[]>("/admin/faq/");
  const [editing, setEditing] = useState<number | "new" | null>(null);
  const [form, setForm] = useState(empty);
  const [error, setError] = useState("");

  const start = (item: Item | null) => {
    setError("");
    setEditing(item ? item.id : "new");
    setForm(item ? { ...item } : { ...empty, position: (list.data?.length ?? 0) + 1 });
  };

  const save = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await authApi(editing === "new" ? "/admin/faq/" : `/admin/faq/${editing}/`, {
        method: editing === "new" ? "POST" : "PATCH",
        body: JSON.stringify(form),
      });
      setEditing(null);
      list.reload();
    } catch (err) {
      setError(apiMessage(err));
    }
  };

  const remove = async (item: Item) => {
    if (!(await ask({ title: "Асуулт устгах уу?", message: `«${item.question}»`, confirmLabel: "Устгах" }))) return;
    try {
      await authApi(`/admin/faq/${item.id}/`, { method: "DELETE" });
      list.reload();
    } catch (err) {
      setError(apiMessage(err));
    }
  };

  return (
    <>
      {confirmDialog}
      <PageHead title="Асуулт хариулт" sub="Landing хуудасны «Асуулт хариулт» хэсэгт харагдана.">
        <button type="button" className="btn btn-primary" onClick={() => start(null)}>
          + Асуулт нэмэх
        </button>
      </PageHead>

      {editing !== null && (
        <form className={a.card} onSubmit={save} style={{ marginBottom: 16 }}>
          <div className={a.form}>
            <label className={a.wide}>
              Асуулт
              <input className={a.input} value={form.question} onChange={(e) => setForm({ ...form, question: e.target.value })} required />
            </label>
            <label className={a.wide}>
              Хариулт
              <textarea
                className={a.textarea}
                rows={4}
                value={form.answer}
                onChange={(e) => setForm({ ...form, answer: e.target.value })}
                required
              />
            </label>
            <label className={a.wide}>
              Асуулт (англи) <span className={a.hint}>(хоосон бол монголоороо харагдана)</span>
              <input
                className={a.input}
                value={form.question_en}
                onChange={(e) => setForm({ ...form, question_en: e.target.value })}
                placeholder={form.question}
              />
            </label>
            <label className={a.wide}>
              Хариулт (англи)
              <textarea
                className={a.textarea}
                rows={4}
                value={form.answer_en}
                onChange={(e) => setForm({ ...form, answer_en: e.target.value })}
                placeholder={form.answer}
              />
            </label>
            <label>
              Дараалал
              <input
                className={a.input}
                type="number"
                min={0}
                value={form.position}
                onChange={(e) => setForm({ ...form, position: Number(e.target.value) })}
              />
            </label>
            <label className={a.check}>
              <input type="checkbox" checked={form.is_published} onChange={(e) => setForm({ ...form, is_published: e.target.checked })} />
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
              <th className={a.num}>#</th>
              <th>Асуулт / Хариулт</th>
              <th>Төлөв</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {list.data?.map((item) => (
              <tr key={item.id}>
                <td className={a.num}>{item.position}</td>
                <td>
                  <strong>{item.question}</strong>
                  <div className={a.muted} style={{ whiteSpace: "pre-line" }}>
                    {item.answer}
                  </div>
                </td>
                <td>
                  <Badge status={item.is_published ? "paid" : "cancelled"} label={item.is_published ? "Нийтэлсэн" : "Нуусан"} />
                </td>
                <td>
                  <div className={a.actions}>
                    <button type="button" className={`btn btn-ghost ${a.small}`} onClick={() => start(item)}>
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
        {list.data?.length === 0 && <Empty>Асуулт нэмээгүй байна.</Empty>}
      </div>
    </>
  );
}
