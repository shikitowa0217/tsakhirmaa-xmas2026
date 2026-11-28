"use client";

import { useState, type ReactNode } from "react";
import type { Contest } from "@/lib/api";
import { FALLBACK_EVENT, SOON } from "@/lib/event";
import { useEventInfo } from "@/lib/useEvent";
import { dateOnly, money } from "@/lib/format";
import r from "./CosplayRules.module.css";

/*
 * Багийн косплэй тэмцээний удирдамж (Cosplay-X.docx) — вэб хуудасны хэлбэрээр.
 * Энэ тэмцээнд зориулсан бүтэц; хураамж, багийн тоо, хугацааг админы тохиргооноос авна.
 */

// Удирдамжийн дагуу — backend-ийн PERFORMANCE_LABELS-тэй ижил.
const DURATIONS = [
  { members: 3, time: "2:00" },
  { members: 4, time: "3:00" },
  { members: 5, time: "4:00" },
  { members: 6, time: "5:00" },
  { members: 7, time: "6:00" },
];

const CRITERIA = [
  "Косплэй эд хэрэглэлийг өөрийн гараар урласан байдал",
  "Оёдол эсвэл наалт, хийц ажиллагааны цэвэр байдал",
  "Нүүр будалтын техник",
  "Дүрээ мэдрэх",
  "Үзүүлбэр дэх гүйцэтгэлийн хувь",
  "Нийт үзүүлбэрийн гүйцэтгэл",
  "Нийт үзүүлбэрийн найруулга",
];

const PRIZES = [
  { place: 2, amount: 1_000_000, extras: ["Өргөмжлөл", "Гарын бэлэг"], tone: "silver" },
  { place: 1, amount: 1_500_000, extras: ["Цом", "Өргөмжлөл", "Гарын бэлэг"], tone: "gold" },
  { place: 3, amount: 500_000, extras: ["Өргөмжлөл", "Гарын бэлэг"], tone: "bronze" },
] as const;

const Icon = ({ d }: { d: ReactNode }) => (
  <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.8"
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {d}
  </svg>
);

const ICONS = {
  calendar: <Icon d={<><rect x="3" y="5" width="18" height="16" rx="2" /><path d="M3 10h18M8 3v4M16 3v4" /></>} />,
  team: <Icon d={<><circle cx="9" cy="8" r="3" /><circle cx="17" cy="9" r="2.5" /><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6M15 20c0-2 1-4 3-4.5 1.8.4 3 2 3 4.5" /></>} />,
  coin: <Icon d={<><circle cx="12" cy="12" r="9" /><path d="M9 9.5c0-1.4 1.3-2.5 3-2.5s3 1.1 3 2.5-1.3 2-3 2.5-3 1.1-3 2.5 1.3 2.5 3 2.5 3-1.1 3-2.5M12 5.5v13" /></>} />,
  stage: <Icon d={<><path d="M4 20V9l8-5 8 5v11" /><path d="M9 20v-6h6v6" /></>} />,
  check: <Icon d={<path d="M5 12.5l4.5 4.5L19 7" />} />,
};

function Section({ eyebrow, title, children }: { eyebrow: string; title: string; children: ReactNode }) {
  return (
    <section className={r.section}>
      <span className={r.eyebrow}>{eyebrow}</span>
      <h2 className={r.title}>{title}</h2>
      {children}
    </section>
  );
}

export default function CosplayRules({ contest }: { contest: Contest }) {
  const [now] = useState(() => Date.now());
  const event = useEventInfo() ?? FALLBACK_EVENT;
  const timeline = [
    {
      date: contest.registration_deadline,
      title: "Бүртгэл, хураамж",
      text: "Гишүүн бүрийн хураамжийг шилжүүлснээр бүртгэл баталгаажна.",
    },
    {
      date: contest.materials_deadline,
      title: "Ая, зохиол",
      text: "Үзүүлбэрийн аяа болон зохиолоо сайтын «Бүртгэл» хэсэгт байршуулна.",
    },
    {
      date: event.startsAt,
      title: "Тэмцээн",
      text: event.venueTBA ? "Тайзны үзүүлбэр" : `${event.venue} · тайзны үзүүлбэр`,
      always: true,
    },
  ]
    .filter((t) => t.date || t.always)
    // Огноогоор эрэмбэлнэ; огноогүй (зарлагдаагүй) тэмцээн хамгийн сүүлд.
    .sort((a, b) => (a.date ? new Date(a.date).getTime() : Infinity) - (b.date ? new Date(b.date).getTime() : Infinity));

  return (
    <div className={r.wrap}>
      <div className={r.intro}>
        <p className={r.lead}>
          Зул сарын баяр, шинэ жилийг угтан косплэй уран бүтээлчдэд чадвараа дүгнэх, багаар нэг уран бүтээл дээр хамтран
          ажиллах, чөлөөт цагаа зөв, боловсон өнгөрүүлэх боломж олгох тэмцээн.
        </p>
        <p className={r.muted}>
          Косплэй, анимэ, дүрслэх болон тайзны урлагт дуртай уран бүтээлч, шинэ сонирхогч хэн бүхэнд нээлттэй.
        </p>
      </div>

      <div className={r.facts}>
        <div className={r.fact}>
          <span className={r.factIcon}>{ICONS.calendar}</span>
          <span className={r.factLabel}>Хэзээ, хаана</span>
          <strong>{event.dateLabel}</strong>
          {!event.venueTBA && <small>{event.venue}</small>}
        </div>
        <div className={r.fact}>
          <span className={r.factIcon}>{ICONS.team}</span>
          <span className={r.factLabel}>Баг</span>
          <strong>3–7 гишүүн</strong>
          <small>{contest.max_teams ? `Нийт ${contest.max_teams} баг` : "Багийн тоо хязгааргүй"}</small>
        </div>
        <div className={r.fact}>
          <span className={r.factIcon}>{ICONS.coin}</span>
          <span className={r.factLabel}>Бүртгэлийн хураамж</span>
          <strong>{contest.fee > 0 ? money(contest.fee) : "Тун удахгүй"}</strong>
          <small>гишүүн тус бүрээс</small>
        </div>
        <div className={r.fact}>
          <span className={r.factIcon}>{ICONS.stage}</span>
          <span className={r.factLabel}>Хэлбэр</span>
          <strong>Нэг шаттай</strong>
          <small>тайзны үзүүлбэр</small>
        </div>
      </div>

      <Section eyebrow="Хуваарь" title="Чухал хугацаа">
        <ol className={r.timeline}>
          {timeline.map((t) => {
            const past = t.date ? new Date(t.date).getTime() < now : false;
            return (
              <li key={t.title} className={past ? r.past : ""}>
                <span className={r.dot} aria-hidden="true" />
                <span className={r.when}>{t.date ? dateOnly(t.date) : SOON}</span>
                <strong>{t.title}</strong>
                <span className={r.muted}>{t.text}</span>
                {past && <span className={r.pastTag}>Өнгөрсөн</span>}
              </li>
            );
          })}
        </ol>
      </Section>

      <Section eyebrow="Үзүүлбэр" title="Үзүүлбэрийн хугацаа">
        <div className={r.durations}>
          {DURATIONS.map((d) => (
            <div key={d.members} className={r.duration}>
              <strong>{d.time}</strong>
              <span>{d.members} гишүүн</span>
            </div>
          ))}
        </div>
      </Section>

      <Section eyebrow="Шаардлага" title="Анхаарах зүйлс">
        <ul className={r.checks}>
          <li>
            <span>{ICONS.check}</span>
            <p>
              Хувцас хэрэглэлийн <strong>60-аас дээш хувийг</strong> гараар урласан байна.
            </p>
          </li>
          <li>
            <span>{ICONS.check}</span>
            <p>
              Дүр нь заавал олон нийтэд хүрсэн <strong>албан ёсны дүр</strong> байна.
            </p>
          </li>
          <li>
            <span>{ICONS.check}</span>
            <p>
              Уран бүтээлийн сэдэв <strong>чөлөөтэй</strong>.
            </p>
          </li>
          <li>
            <span>{ICONS.check}</span>
            <p>
              Үзүүлбэрийн <strong>зохиол, ая</strong>-г
              {contest.materials_deadline ? ` ${dateOnly(contest.materials_deadline)}-ны дотор` : ""} сайтын
              «Бүртгэл» хэсэгт байршуулна.
            </p>
          </li>
        </ul>
      </Section>

      <Section eyebrow="Шүүлт" title="Шүүлтийн шалгуур">
        <ol className={r.criteria}>
          {CRITERIA.map((c, i) => (
            <li key={c}>
              <span className={r.num}>{i + 1}</span>
              {c}
            </li>
          ))}
        </ol>
        <p className={r.muted}>
          Шүүгч бүр 7 шалгуураар нийт <strong className={r.strong}>70 оноо</strong>-ны түвшинд дүгнэж, шагналт байрыг
          бүх шүүгчийн нийлбэр оноогоор тодруулна.
        </p>
      </Section>

      <Section eyebrow="Шагнал" title="Шагналын сан">
        <div className={r.podium}>
          {PRIZES.map((p) => (
            <div key={p.place} className={`${r.prize} ${r[p.tone]}`}>
              <span className={r.place}>{p.place}</span>
              <span className={r.placeLabel}>{p.place}-р байр</span>
              <strong>{money(p.amount)}</strong>
              <ul>
                {p.extras.map((e) => (
                  <li key={e}>{e}</li>
                ))}
              </ul>
            </div>
          ))}
        </div>
        <p className={r.muted}>Шагналт байр багаар тооцогдоно.</p>
      </Section>

      <p className={r.organizer}>
        <span>Зохион байгуулагч</span>
        Цахирмаа Хавар НҮТББ
      </p>
    </div>
  );
}
