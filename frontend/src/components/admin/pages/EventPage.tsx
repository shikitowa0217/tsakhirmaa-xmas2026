"use client";

import { useState, type FormEvent } from "react";
import { a, PageHead } from "@/components/admin/ui";
import { apiMessage, useAdmin } from "@/components/admin/useAdmin";
import { useAuth } from "@/lib/auth";
import { VENUE } from "@/lib/event";
import { refreshEvent } from "@/lib/useEvent";

type EventForm = {
  date: string;
  start_time: string;
  end_time: string;
  date_tba: boolean;
};
type EventData = EventForm & { id: number; name: string };

const toForm = (d: EventData): EventForm => ({
  date: d.date,
  start_time: d.start_time.slice(0, 5),
  end_time: d.end_time.slice(0, 5),
  date_tba: d.date_tba,
});

export default function EventPage() {
  const event = useAdmin<EventData>("/admin/event/");
  if (event.error) return <p className={a.error}>{event.error}</p>;
  if (!event.data) return <p className={a.muted}>Ачаалж байна...</p>;
  return <EventEditor initial={event.data} />;
}

function EventEditor({ initial }: { initial: EventData }) {
  const { authApi } = useAuth();
  const [form, setForm] = useState(() => toForm(initial));
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  const [saving, setSaving] = useState(false);

  const set = <K extends keyof EventForm>(key: K, value: EventForm[K]) => {
    setSaved(false);
    setForm({ ...form, [key]: value });
  };

  const save = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    setSaving(true);
    try {
      const data = await authApi<EventData>("/admin/event/", { method: "PATCH", body: JSON.stringify(form) });
      setForm(toForm(data));
      refreshEvent();
      setSaved(true);
    } catch (err) {
      setError(apiMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <PageHead title="Үндсэн мэдээлэл" sub="Сайтын hero, header, footer, «Байршил» хэсэг болон тасалбарын имэйлд харагдана." />

      <form onSubmit={save}>
        <section className={a.section}>
          <h2>Огноо, цаг</h2>
          <div className={`${a.card} ${a.form}`}>
            <label>
              Огноо
              <input className={a.input} type="date" value={form.date} onChange={(e) => set("date", e.target.value)} required />
            </label>
            <label>
              Эхлэх цаг
              <input className={a.input} type="time" value={form.start_time} onChange={(e) => set("start_time", e.target.value)} required />
            </label>
            <label>
              Дуусах цаг
              <input className={a.input} type="time" value={form.end_time} onChange={(e) => set("end_time", e.target.value)} required />
            </label>
            <label className={`${a.check} ${a.wide}`}>
              <input type="checkbox" checked={form.date_tba} onChange={(e) => set("date_tba", e.target.checked)} />
              Огноо зарлагдаагүй — сайтад «Тун удахгүй» гэж харагдана
            </label>
          </div>
        </section>

        <section className={a.section}>
          <h2>Байршил</h2>
          <div className={a.card}>
            <p className={a.muted} style={{ margin: 0 }}>
              <a href={VENUE.link} target="_blank" rel="noopener noreferrer">{VENUE.mn}</a> ({VENUE.en}). Байршил кодонд
              тогтмол бичигдсэн тул эндээс өөрчлөгдөхгүй.
            </p>
          </div>
        </section>

        <div className={a.actions} style={{ marginTop: 20 }}>
          <button type="submit" className="btn btn-primary" disabled={saving}>
            {saving ? "Хадгалж байна..." : "Хадгалах"}
          </button>
          {saved && <span className={a.ok}>Хадгаллаа. Сайтад 1 минутын дотор шинэчлэгдэнэ.</span>}
        </div>
        {error && <p className={a.error}>{error}</p>}
      </form>
    </>
  );
}
