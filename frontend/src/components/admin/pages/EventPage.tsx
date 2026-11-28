"use client";

import { useState, type FormEvent } from "react";
import { a, PageHead } from "@/components/admin/ui";
import { apiMessage, useAdmin } from "@/components/admin/useAdmin";
import { useAuth } from "@/lib/auth";
import { refreshEvent } from "@/lib/useEvent";

type EventForm = {
  date: string;
  start_time: string;
  end_time: string;
  date_tba: boolean;
  venue: string;
  address: string;
  venue_tba: boolean;
  map_embed: string;
};
type EventData = EventForm & { id: number; name: string; map_link: string };

const EMBED_PREFIX = "https://www.google.com/maps/embed?";

/** Бүтэн <iframe> код эсвэл холбоосоос src-г гаргана (урьдчилан харахад). Backend мөн адил шалгана. */
function embedSrc(value: string): string | null {
  const src = (value.match(/src\s*=\s*["']([^"']+)["']/i)?.[1] ?? value).replaceAll("&amp;", "&").trim();
  return src.startsWith(EMBED_PREFIX) ? src : null;
}

const toForm = (d: EventData): EventForm => ({
  date: d.date,
  start_time: d.start_time.slice(0, 5),
  end_time: d.end_time.slice(0, 5),
  date_tba: d.date_tba,
  venue: d.venue,
  address: d.address,
  venue_tba: d.venue_tba,
  map_embed: d.map_embed,
});

export default function EventPage() {
  const event = useAdmin<EventData>("/admin/event/");
  if (event.error) return <p className={a.error}>{event.error}</p>;
  if (!event.data) return <p className={a.muted}>Ачаалж байна...</p>;
  return <EventEditor initial={event.data} />;
}

function EventEditor({ initial }: { initial: EventData }) {
  const { authApi } = useAuth();
  const [current, setCurrent] = useState(initial);
  const [form, setForm] = useState(() => toForm(initial));
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  const [saving, setSaving] = useState(false);

  const set = <K extends keyof EventForm>(key: K, value: EventForm[K]) => {
    setSaved(false);
    setForm({ ...form, [key]: value });
  };
  const preview = form.map_embed ? embedSrc(form.map_embed) : null;

  const save = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    setSaving(true);
    try {
      const data = await authApi<EventData>("/admin/event/", { method: "PATCH", body: JSON.stringify(form) });
      setCurrent(data);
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
      <PageHead title="Өдөрлөгийн мэдээлэл" sub="Сайтын hero, header, footer, «Байршил» хэсэг болон тасалбарын имэйлд харагдана." />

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
          <div className={`${a.card} ${a.form}`}>
            <label>
              Газрын нэр
              <input className={a.input} value={form.venue} onChange={(e) => set("venue", e.target.value)} placeholder="МҮЭСТО, Их танхим" required />
            </label>
            <label>
              Дэлгэрэнгүй хаяг <span className={a.hint}>(заавал биш)</span>
              <input className={a.input} value={form.address} onChange={(e) => set("address", e.target.value)} />
            </label>
            <label className={a.wide}>
              Газрын зургийн embed код <span className={a.hint}>(заавал биш)</span>
              <textarea
                className={`${a.textarea} ${a.mono}`}
                rows={4}
                value={form.map_embed}
                onChange={(e) => set("map_embed", e.target.value)}
                placeholder='<iframe src="https://www.google.com/maps/embed?pb=..." ...></iframe>'
              />
              <span className={a.hint}>
                Google Maps дээр газраа олоод «Share» → «Embed a map» → «Copy HTML» дарж, кодоо энд бүтнээр нь буулгана.
              </span>
            </label>
            {form.map_embed && !preview && (
              <p className={`${a.error} ${a.wide}`}>Энэ нь Google Maps-ийн embed код биш байна.</p>
            )}
            {preview && (
              <iframe
                className={a.wide}
                src={preview}
                title="Газрын зураг (урьдчилан харах)"
                loading="lazy"
                referrerPolicy="strict-origin-when-cross-origin"
                style={{ width: "100%", height: 280, border: 0, borderRadius: 8 }}
              />
            )}
            {current.map_link && preview === current.map_embed && (
              <a className={`${a.wide} ${a.muted}`} href={current.map_link} target="_blank" rel="noopener noreferrer">
                «Google Maps-д нээх» холбоос: {current.map_link}
              </a>
            )}
            <label className={`${a.check} ${a.wide}`}>
              <input type="checkbox" checked={form.venue_tba} onChange={(e) => set("venue_tba", e.target.checked)} />
              Байршил зарлагдаагүй — сайтад «Тун удахгүй» гэж харагдана
            </label>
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
