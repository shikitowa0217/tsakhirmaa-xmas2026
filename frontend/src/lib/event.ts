export const BASE_PATH = process.env.NEXT_PUBLIC_BASE_PATH ?? "";

/** Backend API-ийн угтвар (nginx дээр /xmas2026/api → Django). */
export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? `${BASE_PATH}/api`;

export const img = (name: string) => `${BASE_PATH}/images/${name}`;

export const SOON = "Тун удахгүй";

export const EVENT_NAME = "Cosplay X-Mas with Tsakhirmaa";

/** Backend-ийн /event/ хариунаас сайтад хэрэглэгдэх хэсэг (Админ → «Өдөрлөгийн мэдээлэл»-ээс засна). */
export type EventRaw = {
  name: string;
  date: string;
  start_time: string;
  end_time: string;
  venue: string;
  address: string;
  map_embed: string;
  map_link: string;
  date_tba: boolean;
  venue_tba: boolean;
};

export type EventInfo = {
  name: string;
  dateTBA: boolean;
  venueTBA: boolean;
  /** 2027-01-17 — <time dateTime>-д. Зарлагдаагүй бол null. */
  isoDate: string | null;
  /** Эхлэх мөч (ISO, Улаанбаатарын цагаар). Зарлагдаагүй бол null. */
  startsAt: string | null;
  /** 2027.01.17 */
  dateLabel: string;
  /** 2027 оны 1 сарын 17 */
  dateLong: string;
  /** 17 Jan 2027 — hero постер */
  dateShort: string;
  weekday?: string;
  /** 12:00 – 18:00 */
  timeLabel: string;
  /** Огноо · цаг — зарлагдаагүй үед зөвхөн «Тун удахгүй». */
  when: string;
  venue: string;
  address: string;
  map: { embed: string; link: string } | null;
};

const WEEKDAYS = ["Ням", "Даваа", "Мягмар", "Лхагва", "Пүрэв", "Баасан", "Бямба"];
const MONTHS_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const hm = (t: string) => t.slice(0, 5);

export function toEventInfo(raw: EventRaw): EventInfo {
  const [y, m, d] = raw.date.split("-").map(Number);
  const dateTBA = raw.date_tba || !y;
  const venueTBA = raw.venue_tba || !raw.venue;
  const timeLabel = `${hm(raw.start_time)} – ${hm(raw.end_time)}`;
  const dateLabel = dateTBA ? SOON : raw.date.replaceAll("-", ".");
  return {
    name: raw.name || EVENT_NAME,
    dateTBA,
    venueTBA,
    isoDate: dateTBA ? null : raw.date,
    startsAt: dateTBA ? null : `${raw.date}T${hm(raw.start_time)}:00+08:00`,
    dateLabel,
    dateLong: dateTBA ? SOON : `${y} оны ${m} сарын ${d}`,
    dateShort: dateTBA ? SOON : `${d} ${MONTHS_EN[m - 1]} ${y}`,
    weekday: dateTBA ? undefined : WEEKDAYS[new Date(Date.UTC(y, m - 1, d)).getUTCDay()],
    timeLabel,
    when: dateTBA ? SOON : `${dateLabel} · ${timeLabel}`,
    venue: venueTBA ? SOON : raw.venue,
    address: venueTBA ? "" : raw.address,
    map: !venueTBA && raw.map_embed ? { embed: raw.map_embed, link: raw.map_link } : null,
  };
}

/** Backend-тэй холбогдож чадахгүй үед (жишээ нь build үед) харагдах утга. */
export const FALLBACK_EVENT = toEventInfo({
  name: EVENT_NAME,
  date: "2027-01-17",
  start_time: "12:00:00",
  end_time: "18:00:00",
  venue: "МҮЭСТО, Их танхим",
  address: "",
  map_embed:
    "https://www.google.com/maps/embed?pb=!1m18!1m12!1m3!1d562.1722526496435!2d106.89441602418165!3d47.91400012422342!2m3!1f0!2f0!3f0!3m2!1i1024!2i768!4f13.1!3m3!1m2!1s0x5d9692561b2befef%3A0xcebd6657d01d56fb!2z0JzSrtCt0KHQotCe!5e0!3m2!1sen!2smn!4v1795895159400!5m2!1sen!2smn",
  map_link: "https://maps.google.com/?cid=14897175669751240443",
  date_tba: false,
  venue_tba: false,
});

export const ORGANIZER = "Цахирмаа Хавар НҮТББ";

/** Canonical домэйн (www биш). nginx www → энэ рүү 301 хийнэ. */
export const SITE_URL = "https://tsahirmaa-haru.com";

/** Hero постер дээр харагдах сайтын хаяг. */
export const SITE_LABEL = "tsahirmaa-haru.com/xmas2026";
export const COPYRIGHT = `© 2026 ${ORGANIZER}`;

export const CONTACT = {
  phone: "8595-1760",
  tel: "+97685951760",
  email: "tsakhirmaa.haru@gmail.com",
  socials: [
    { kind: "facebook", label: "Facebook", href: "https://www.facebook.com/tsahirmaaa" },
    { kind: "instagram", label: "Instagram", href: "https://www.instagram.com/pandora_cosplay_team" },
    { kind: "youtube", label: "YouTube", href: "https://www.youtube.com/@pandoraentertaimentcosplayteam" },
    { kind: "discord", label: "Discord", href: "https://discord.gg/5T5Xc6ubY" },
    { kind: "tribe", label: "Tribe", href: "https://app.tribe.mn/community/5c02eb67-1bfc-475a-bb8f-1d4dd81497df" },
  ],
} as const;

/** «Бидний тухай» хуудас, цэсийг түр нуух. */
export const ABOUT_ENABLED = false;

export const NAV = [
  { href: "/tickets", label: "Тасалбар" },
  { href: "/contest/cosplay", label: "Косплей тэмцээн" },
  { href: "/#program", label: "Хөтөлбөр" },
  { href: "/#venue", label: "Байршил" },
  { href: "/faq", label: "Асуулт хариулт" },
  // «Бидний тухай» түр нуусан — ABOUT_ENABLED-ийг true болгоход буцаж гарна.
  ...(ABOUT_ENABLED ? [{ href: "/about", label: "Бидний тухай" } as const] : []),
] as const;
