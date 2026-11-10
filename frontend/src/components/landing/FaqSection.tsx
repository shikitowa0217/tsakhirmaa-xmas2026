"use client";

import { useEvent } from "@/lib/useEvent";
import s from "./Section.module.css";
import f from "./FaqSection.module.css";

export default function FaqSection() {
  const { data } = useEvent();
  const items = data?.faq ?? [];

  return (
    <section id="faq" className={`container ${s.section}`} aria-labelledby="faq-title">
      <div className={s.head}>
        <span className={s.eyebrow}>FAQ</span>
        <h2 id="faq-title" className={s.title}>
          Асуулт хариулт
        </h2>
      </div>
      {data && items.length === 0 && <div className={`${s.card} ${s.soon}`}>Тун удахгүй.</div>}
      {items.length > 0 && (
        <div className={f.list}>
          {items.map((q) => (
            <details key={q.id} className={f.item}>
              <summary>{q.question}</summary>
              <p>{q.answer}</p>
            </details>
          ))}
        </div>
      )}
    </section>
  );
}
