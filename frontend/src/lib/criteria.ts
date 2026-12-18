import type { ContestRules, CriteriaGroup } from "./api";
import type { Lang } from "./lang";

/** Бүлгийн үсэг: А, Б, В … (Монгол цагаан толгойн дарааллаар). */
const LETTERS = "АБВГДЕЖЗИКЛМНОПРСТУФ";
const LETTERS_EN = "ABCDEFGHIJKLMNOPQRST";
export const groupLetter = (i: number, lang: Lang = "mn") => (lang === "en" ? LETTERS_EN : LETTERS)[i] ?? String(i + 1);

export const groupPoints = (g: { items: { points: number | string }[] }) =>
  g.items.reduce((sum, it) => sum + (Number(it.points) || 0), 0);

export const totalPoints = (groups: { items: { points: number | string }[] }[]) =>
  groups.reduce((sum, g) => sum + groupPoints(g), 0);

/** Хүснэгтийн мөрүүд: бүлгийн гарчиг (байвал) + шалгуурууд, дугаар бүлэг дамжин үргэлжилнэ. */
export function criteriaRows(groups: CriteriaGroup[], lang: Lang) {
  let n = 0;
  return groups.map((g, gi) => ({
    letter: groupLetter(gi, lang),
    title: g.title,
    points: groupPoints(g),
    items: g.items.map((it) => ({ ...it, num: ++n })),
  }));
}

/**
 * Удирдамжийн англи хувилбар. Оноо, байр, мөнгөн дүн, мөрийн тоо үргэлж монголоос — зөвхөн текст нь
 * rules_en-ээс ирнэ, ингэснээр хоёр хэлэнд тоо зөрөхгүй. Англи нь хоосон хэсэг монголоороо.
 */
export function localizeRules(mn: ContestRules, en: ContestRules, lang: Lang): ContestRules {
  if (lang === "mn") return mn;
  return {
    lead: en.lead || mn.lead,
    audience: en.audience || mn.audience,
    format_title: en.format_title || mn.format_title,
    format_sub: en.format_sub || mn.format_sub,
    requirements: en.requirements.length ? en.requirements : mn.requirements,
    criteria: mn.criteria.map((g, gi) => ({
      title: en.criteria[gi]?.title || g.title,
      items: g.items.map((it, ii) => {
        const tr = en.criteria[gi]?.items[ii];
        return { ...it, name: tr?.name || it.name, description: tr?.description || it.description };
      }),
    })),
    scoring_note: en.scoring_note || mn.scoring_note,
    prizes: mn.prizes.map((p) => {
      const extras = en.prizes.find((x) => x.place === p.place)?.extras;
      return { ...p, extras: extras?.length ? extras : p.extras };
    }),
    prize_note: en.prize_note || mn.prize_note,
    organizer: en.organizer || mn.organizer,
  };
}
