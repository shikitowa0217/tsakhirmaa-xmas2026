"use client";

import { useState, type CSSProperties, type ReactNode } from "react";
import type { Contest, ContestPrize } from "@/lib/api";
import { FALLBACK_EVENT, SOON, SOON_EN, localizeEvent } from "@/lib/event";
import { useEventInfo } from "@/lib/useEvent";
import { dateOnly, money } from "@/lib/format";
import { COSPLAY_RULES, COSPLAY_RULES_EN, COSPLAY_SLUG } from "@/lib/cosplayRules";
import { criteriaRows, localizeRules, totalPoints } from "@/lib/criteria";
import { useLang } from "@/lib/lang";
import { slotsLabel } from "@/lib/materials";
import r from "./ContestGuide.module.css";

/*
 * Тэмцээний удирдамж — вэб хуудасны хэлбэрээр (косплей, карт тоглоом, дуу гэх мэт бүх тэмцээнд).
 * Косплейн текст, шалгуур, шагнал кодонд тогтмол (lib/cosplayRules.ts); бусад тэмцээнийх админ панелаас
 * (contest.rules) ирнэ. Хураамж, багийн тоо, хугацаа бүгдэд админы тохиргооноос; хоосон хэсэг харагдахгүй. Багийн гишүүд (3–7), үзүүлбэрийн хугацаа нь косплей (багийн) маягтын
 * бүртгэлийн логиктой холбоотой тул зөвхөн тэр маягттай тэмцээнд харагдана.
 */

// Косплей (багийн) маягтын дагуу — backend-ийн PERFORMANCE_LABELS-тэй ижил.
const DURATIONS = [
  { members: 3, time: "2:00" },
  { members: 4, time: "3:00" },
  { members: 5, time: "4:00" },
  { members: 6, time: "5:00" },
  { members: 7, time: "6:00" },
];

const TONES: Record<number, string> = { 1: "gold", 2: "silver", 3: "bronze" };

/** «**тод**» тэмдэглэгээтэй текстийг тод үсэгтэйгээр харуулна. */
function rich(text: string, strongClass?: string): ReactNode {
  return text.split("**").map((part, i) =>
    i % 2 ? (
      <strong key={i} className={strongClass}>
        {part}
      </strong>
    ) : (
      part
    ),
  );
}

/** Индэр: 3 шагнал бол 2-1-3 дарааллаар (1-р байр голд), бусад үед байрны дарааллаар. */
function podiumOrder(prizes: ContestPrize[]): ContestPrize[] {
  const sorted = [...prizes].sort((x, y) => x.place - y.place);
  return sorted.length === 3 ? [sorted[1], sorted[0], sorted[2]] : sorted;
}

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

export default function ContestGuide({ contest }: { contest: Contest }) {
  const { lang, t } = useLang();
  const [now] = useState(() => Date.now());
  const event = useEventInfo() ?? localizeEvent(FALLBACK_EVENT, lang);
  const rules =
    contest.slug === COSPLAY_SLUG
      ? localizeRules(COSPLAY_RULES, COSPLAY_RULES_EN, lang)
      : localizeRules(contest.rules, contest.rules_en, lang);
  // Косплей (багийн) маягт — гишүүдийн тоо, үзүүлбэрийн хугацаа, гишүүн тус бүрийн хураамжтай.
  const team = contest.form_type === "cosplay_team";
  // Сайтаар бүртгэл авахгүй тэмцээнд (зөвхөн удирдамж) материал байршуулах алхам байхгүй.
  const slots = contest.has_registration ? contest.material_slots : [];
  const prizes = podiumOrder(rules.prizes);
  const criteria = criteriaRows(rules.criteria, lang);
  const total = totalPoints(rules.criteria);
  const hasDesc = rules.criteria.some((g) => g.items.some((it) => it.description));
  const timeline = [
    {
      date: contest.registration_deadline,
      title: team ? t("Бүртгэл, хураамж", "Registration and fee") : t("Бүртгэл хаагдана", "Registration closes"),
      text: team
        ? t(
            "Гишүүн бүрийн хураамжийг шилжүүлснээр бүртгэл баталгаажна.",
            "Your registration is confirmed once the fee for every member is paid.",
          )
        : "",
    },
    {
      date: slots.length > 0 ? contest.materials_deadline : null,
      title: slotsLabel(slots, lang),
      text: t("Сайтын «Бүртгэл» хэсэгт байршуулна.", "Upload them in the “Registration” section of this site."),
    },
    {
      date: event.startsAt,
      title: t("Тэмцээн", "Contest day"),
      // Косплей: өмнөх шигээ «Тайзны үзүүлбэр»; бусад тэмцээнд байршил, хэлбэр (админы тохиргоо).
      text: team
        ? event.venueTBA
          ? t("Тайзны үзүүлбэр", "Stage performance")
          : `${event.venue} · ${t("тайзны үзүүлбэр", "stage performance")}`
        : [event.venueTBA ? "" : event.venue, rules.format_title].filter(Boolean).join(" · "),
      always: true,
    },
  ]
    .filter((step) => step.date || step.always)
    // Огноогоор эрэмбэлнэ; огноогүй (зарлагдаагүй) тэмцээн хамгийн сүүлд.
    .sort((a, b) => (a.date ? new Date(a.date).getTime() : Infinity) - (b.date ? new Date(b.date).getTime() : Infinity));

  return (
    <div className={r.wrap}>
      {(rules.lead || rules.audience) && (
        <div className={r.intro}>
          {rules.lead && <p className={r.lead}>{rich(rules.lead)}</p>}
          {rules.audience && <p className={r.muted}>{rich(rules.audience)}</p>}
        </div>
      )}

      <div className={r.facts}>
        <div className={r.fact}>
          <span className={r.factIcon}>{ICONS.calendar}</span>
          <span className={r.factLabel}>{t("Хэзээ, хаана", "When and where")}</span>
          <strong>{event.dateLabel}</strong>
          {!event.venueTBA && <small>{event.venue}</small>}
        </div>
        {team && (
          <div className={r.fact}>
            <span className={r.factIcon}>{ICONS.team}</span>
            <span className={r.factLabel}>{t("Баг", "Team")}</span>
            <strong>{t("3–7 гишүүн", "3–7 members")}</strong>
            <small>
              {contest.max_teams
                ? t(`Нийт ${contest.max_teams} баг`, `${contest.max_teams} teams in total`)
                : t("Багийн тоо хязгааргүй", "No team limit")}
            </small>
          </div>
        )}
        {(team || contest.fee > 0) && (
          <div className={r.fact}>
            <span className={r.factIcon}>{ICONS.coin}</span>
            <span className={r.factLabel}>{team ? t("Бүртгэлийн хураамж", "Registration fee") : t("Оролцооны хураамж", "Entry fee")}</span>
            <strong>{contest.fee > 0 ? money(contest.fee) : t(SOON, SOON_EN)}</strong>
            {team && <small>{t("гишүүн тус бүрээс", "per member")}</small>}
          </div>
        )}
        {(rules.format_title || rules.format_sub) && (
          <div className={r.fact}>
            <span className={r.factIcon}>{ICONS.stage}</span>
            <span className={r.factLabel}>{t("Хэлбэр", "Format")}</span>
            {rules.format_title && <strong>{rules.format_title}</strong>}
            {rules.format_sub && <small>{rules.format_sub}</small>}
          </div>
        )}
      </div>

      <Section eyebrow={t("Хуваарь", "Schedule")} title={t("Чухал хугацаа", "Key dates")}>
        <ol className={r.timeline}>
          {timeline.map((step) => {
            const past = step.date ? new Date(step.date).getTime() < now : false;
            return (
              <li key={step.title} className={past ? r.past : ""}>
                <span className={r.dot} aria-hidden="true" />
                <span className={r.when}>{step.date ? dateOnly(step.date) : t(SOON, SOON_EN)}</span>
                <strong>{step.title}</strong>
                {step.text && <span className={r.muted}>{step.text}</span>}
                {past && <span className={r.pastTag}>{t("Өнгөрсөн", "Past")}</span>}
              </li>
            );
          })}
        </ol>
      </Section>

      {team && (
        <Section eyebrow={t("Үзүүлбэр", "Performance")} title={t("Үзүүлбэрийн хугацаа", "Performance length")}>
          <div className={r.durations}>
            {DURATIONS.map((d) => (
              <div key={d.members} className={r.duration}>
                <strong>{d.time}</strong>
                <span>
                  {d.members} {t("гишүүн", "members")}
                </span>
              </div>
            ))}
          </div>
        </Section>
      )}

      {(rules.requirements.length > 0 || slots.length > 0) && (
      <Section eyebrow={t("Шаардлага", "Requirements")} title={t("Анхаарах зүйлс", "What to know")}>
        <ul className={r.checks}>
          {rules.requirements.map((req) => (
            <li key={req}>
              <span>{ICONS.check}</span>
              <p>{rich(req)}</p>
            </li>
          ))}
          {/* Материалын нэрс, хугацаа тохиргооноос автоматаар */}
          {slots.length > 0 && (
            <li>
              <span>{ICONS.check}</span>
              <p>
                <strong>{t("Материал", "Materials")}</strong> ({slotsLabel(slots, lang)})
                {contest.materials_deadline &&
                  t(` — ${dateOnly(contest.materials_deadline)}-ны дотор`, ` — by ${dateOnly(contest.materials_deadline)},`)}{" "}
                {t("сайтын «Бүртгэл» хэсэгт байршуулна.", "upload them in the “Registration” section of this site.")}
              </p>
            </li>
          )}
        </ul>
      </Section>
      )}

      {(criteria.length > 0 || rules.scoring_note) && (
        <Section eyebrow={t("Шүүлт", "Judging")} title={t("Шүүлтийн шалгуур", "Judging criteria")}>
          {criteria.length > 0 && (
            <div className={r.tableWrap}>
              <table className={r.criteria}>
                <thead>
                  <tr>
                    <th scope="col" className={r.colNum}>№</th>
                    <th scope="col">{t("Шалгуур", "Criterion")}</th>
                    {hasDesc && <th scope="col" className={r.colDesc}>{t("Юуг үнэлэх вэ", "What is judged")}</th>}
                    {total > 0 && <th scope="col" className={r.colPts}>{t("Оноо", "Points")}</th>}
                  </tr>
                </thead>
                {criteria.map((g) => (
                  <tbody key={g.letter}>
                    {g.title && (
                      <tr className={r.groupRow}>
                        <th scope="row" className={r.colNum}>{g.letter}</th>
                        <th scope="rowgroup" colSpan={hasDesc ? 2 : 1}>{g.title}</th>
                        {total > 0 && <td className={r.colPts}>{g.points}</td>}
                      </tr>
                    )}
                    {g.items.map((it) => (
                      <tr key={it.num}>
                        <td className={r.colNum}>
                          <span className={r.num}>{it.num}</span>
                        </td>
                        <td className={r.critName}>
                          {it.name}
                          {/* Утсан дээр «Юуг үнэлэх вэ» багана нуугдаж нэрийн доор харагдана */}
                          {it.description && <span className={r.descInline}>{it.description}</span>}
                        </td>
                        {hasDesc && <td className={`${r.colDesc} ${r.muted}`}>{it.description}</td>}
                        {total > 0 && <td className={r.colPts}>{it.points || ""}</td>}
                      </tr>
                    ))}
                  </tbody>
                ))}
                {total > 0 && (
                  <tfoot>
                    <tr>
                      <td className={r.colNum} />
                      <th scope="row" colSpan={hasDesc ? 2 : 1}>{t("НИЙТ", "TOTAL")}</th>
                      <td className={r.colPts}>{total}</td>
                    </tr>
                  </tfoot>
                )}
              </table>
            </div>
          )}
          {rules.scoring_note && <p className={r.muted}>{rich(rules.scoring_note, r.strong)}</p>}
        </Section>
      )}

      {prizes.length > 0 && (
        <Section eyebrow={t("Шагнал", "Prizes")} title={t("Шагналын сан", "Prize pool")}>
          <div
            className={r.podium}
            style={
              prizes.length === 3
                ? undefined
                : ({ "--podium-cols": `repeat(${Math.min(prizes.length, 3)}, 1fr)` } as CSSProperties)
            }
          >
            {prizes.map((p) => (
              <div key={p.place} className={`${r.prize} ${r[TONES[p.place]] ?? ""}`}>
                <span className={r.place}>{p.place}</span>
                <span className={r.placeLabel}>{t(`${p.place}-р байр`, ["1st place", "2nd place", "3rd place"][p.place - 1] ?? `${p.place}th place`)}</span>
                {p.amount > 0 && <strong>{money(p.amount)}</strong>}
                {p.extras.length > 0 && (
                  <ul>
                    {p.extras.map((e) => (
                      <li key={e}>{e}</li>
                    ))}
                  </ul>
                )}
              </div>
            ))}
          </div>
          {rules.prize_note && <p className={r.muted}>{rich(rules.prize_note)}</p>}
        </Section>
      )}

      {rules.organizer && (
        <p className={r.organizer}>
          <span>{t("Зохион байгуулагч", "Organizer")}</span>
          {rules.organizer}
        </p>
      )}
    </div>
  );
}
