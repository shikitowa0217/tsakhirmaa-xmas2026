import type { CriteriaGroup } from "./api";

/** Бүлгийн үсэг: А, Б, В … (Монгол цагаан толгойн дарааллаар). */
const LETTERS = "АБВГДЕЖЗИКЛМНОПРСТУФ";
export const groupLetter = (i: number) => LETTERS[i] ?? String(i + 1);

export const groupPoints = (g: { items: { points: number | string }[] }) =>
  g.items.reduce((sum, it) => sum + (Number(it.points) || 0), 0);

export const totalPoints = (groups: { items: { points: number | string }[] }[]) =>
  groups.reduce((sum, g) => sum + groupPoints(g), 0);

/** Хүснэгтийн мөрүүд: бүлгийн гарчиг (байвал) + шалгуурууд, дугаар бүлэг дамжин үргэлжилнэ. */
export function criteriaRows(groups: CriteriaGroup[]) {
  let n = 0;
  return groups.map((g, gi) => ({
    letter: groupLetter(gi),
    title: g.title,
    points: groupPoints(g),
    items: g.items.map((it) => ({ ...it, num: ++n })),
  }));
}
