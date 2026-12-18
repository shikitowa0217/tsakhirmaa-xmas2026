"use client";

import { useLang } from "@/lib/lang";
import { useEvent } from "@/lib/useEvent";
import s from "./Section.module.css";
import f from "./FaqSection.module.css";

/** «Асуулт хариулт» — тусдаа /faq хуудсанд гарчиг нь h1 байна. */
export default function FaqSection({ heading: Heading = "h2" }: { heading?: "h1" | "h2" }) {
  const { data } = useEvent();
  const { t } = useLang();
  const items = data?.faq ?? [];

  return (
    <section id="faq" className={s.section} aria-labelledby="faq-title">
      <div className={s.head}>
        <span className={s.eyebrow}>FAQ</span>
        <Heading id="faq-title" className={s.title}>
          {t("Асуулт хариулт", "Frequently asked questions")}
        </Heading>
      </div>
      {data && items.length === 0 && <div className={`${s.card} ${s.soon}`}>{t("Тун удахгүй.", "Coming soon.")}</div>}
      {items.length > 0 && (
        <div className={f.list}>
          {items.map((q) => (
            <details key={q.id} className={f.item}>
              <summary>{t(q.question, q.question_en)}</summary>
              <FaqAnswer text={t(q.answer, q.answer_en)} />
            </details>
          ))}
        </div>
      )}
    </section>
  );
}

/** "- " эхэлсэн дараалсан мөрүүдийг жагсаалт, бусдыг догол мөр болгож харуулна. */
function FaqAnswer({ text }: { text: string }) {
  const blocks: { list: boolean; lines: string[] }[] = [];
  for (const raw of text.split("\n")) {
    const line = raw.trim();
    if (!line) continue;
    const isItem = line.startsWith("- ");
    const last = blocks[blocks.length - 1];
    if (isItem && last?.list) last.lines.push(line.slice(2));
    else blocks.push({ list: isItem, lines: [isItem ? line.slice(2) : line] });
  }
  return (
    <div className={f.answer}>
      {blocks.map((b, i) =>
        b.list ? (
          <ul key={i}>
            {b.lines.map((l, j) => (
              <li key={j}>{l}</li>
            ))}
          </ul>
        ) : (
          <p key={i}>{b.lines[0]}</p>
        ),
      )}
    </div>
  );
}
