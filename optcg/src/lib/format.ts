const TZ = "Asia/Ulaanbaatar";

export const money = (n: number | string | null | undefined) =>
  `${Math.round(Number(n ?? 0)).toLocaleString("en-US")}₮`;

const parts = (iso: string, opts: Intl.DateTimeFormatOptions) =>
  Object.fromEntries(
    new Intl.DateTimeFormat("en-GB", { timeZone: TZ, hour12: false, ...opts })
      .formatToParts(new Date(iso))
      .map((p) => [p.type, p.value]),
  );

/** "2026-12-01 10:05" (Улаанбаатарын цагаар) */
export function dateTime(iso: string | null | undefined) {
  if (!iso) return "—";
  const p = parts(iso, { year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" });
  return `${p.year}-${p.month}-${p.day} ${p.hour}:${p.minute}`;
}

export function dateOnly(iso: string | null | undefined) {
  if (!iso) return "—";
  if (/^\d{4}-\d{2}-\d{2}$/.test(iso)) return iso;
  const p = parts(iso, { year: "numeric", month: "2-digit", day: "2-digit" });
  return `${p.year}-${p.month}-${p.day}`;
}

/** datetime-local input-д зориулсан утга */
export function toLocalInput(iso: string | null | undefined) {
  if (!iso) return "";
  const p = parts(iso, { year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" });
  return `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}`;
}

/** datetime-local утгыг Улаанбаатарын (+08:00) ISO болгоно */
export const fromLocalInput = (v: string) => (v ? `${v}:00+08:00` : null);
