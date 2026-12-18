"use client";

import { toEventInfo } from "@/lib/event";
import { useLang } from "@/lib/lang";
import { useEvent } from "@/lib/useEvent";
import s from "./Section.module.css";
import p from "./ProgramSection.module.css";

const hm = (t: string | null) => (t ? t.slice(0, 5) : "");

export default function ProgramSection() {
  const { data } = useEvent();
  const { lang, t } = useLang();
  const items = data?.program ?? [];

  return (
    <section id="program" className={s.section} aria-labelledby="program-title">
      <div className={s.head}>
        <span className={s.eyebrow}>{t("Хөтөлбөр", "Program")}</span>
        <h2 id="program-title" className={s.title}>
          {t("Өдөрлөгийн хөтөлбөр", "Event program")}
        </h2>
        <p className={s.lead}>{data ? toEventInfo(data, lang).when : "\u00a0"}</p>
      </div>
      {data && items.length === 0 && <div className={`${s.card} ${s.soon}`}>{t("Хөтөлбөр тун удахгүй.", "The program is coming soon.")}</div>}
      {items.length > 0 && (
        <ol className={`${s.card} ${p.list}`}>
          {items.map((it) => (
            <li key={it.id} className={p.item}>
              <span className={p.time}>
                {hm(it.start_time)}
                {it.end_time && <small>– {hm(it.end_time)}</small>}
              </span>
              <span className={p.body}>
                <strong>{t(it.title, it.title_en)}</strong>
                {it.description && <span>{t(it.description, it.description_en)}</span>}
              </span>
              {it.stage && <span className={p.stage}>{t(it.stage, it.stage_en)}</span>}
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
