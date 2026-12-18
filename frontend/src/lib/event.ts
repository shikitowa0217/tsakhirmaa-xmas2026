import type { Lang } from "./lang";

export const BASE_PATH = process.env.NEXT_PUBLIC_BASE_PATH ?? "";

/** Backend API-ийн угтвар (nginx дээр /xmas2026/api → Django). */
export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? `${BASE_PATH}/api`;

export const img = (name: string) => `${BASE_PATH}/images/${name}`;

export const SOON = "Тун удахгүй";
export const SOON_EN = "Coming soon";

export const EVENT_NAME = "Cosplay X-Mas with Tsakhirmaa";

/** Өдөрлөг болох газар — админы тохиргооноос биш, энд тогтмол (backend: apps/events/venue.py). */
export const VENUE = {
  mn: "Улаанбаатар Театр",
  en: "Ulaanbaatar Theater",
  embed:
    "https://www.google.com/maps/embed?pb=!1m18!1m12!1m3!1d2673.7339568790885!2d106.92744557699815!3d47.92218497122035" +
    "!2m3!1f0!2f0!3f0!3m2!1i1024!2i768!4f13.1!3m3!1m2!1s0x5d96923fe973b541%3A0x6db7f146b19e6278!2sUlaanbaatar%20Theater" +
    "!5e0!3m2!1sen!2smn!4v1796985991077!5m2!1sen!2smn",
  link: "https://maps.google.com/?cid=7906052956802146936",
};

/** Backend-ийн /event/ хариунаас сайтад хэрэглэгдэх хэсэг (Админ → «Үндсэн мэдээлэл»-ээс засна). */
export type EventRaw = {
  name: string;
  date: string;
  start_time: string;
  end_time: string;
  date_tba: boolean;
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
  /** Өөр хэлээр дахин бэлдэхэд (localizeEvent) */
  raw: EventRaw;
};

const WEEKDAYS = ["Ням", "Даваа", "Мягмар", "Лхагва", "Пүрэв", "Баасан", "Бямба"];
const WEEKDAYS_EN = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
const MONTHS_LONG_EN = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];
const MONTHS_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const hm = (t: string) => t.slice(0, 5);

export function toEventInfo(raw: EventRaw, lang: Lang = "mn"): EventInfo {
  const en = lang === "en";
  const soon = en ? SOON_EN : SOON;
  const [y, m, d] = raw.date.split("-").map(Number);
  const dateTBA = raw.date_tba || !y;
  const timeLabel = `${hm(raw.start_time)} – ${hm(raw.end_time)}`;
  const dateLabel = dateTBA ? soon : raw.date.replaceAll("-", ".");
  return {
    name: raw.name || EVENT_NAME,
    dateTBA,
    venueTBA: false,
    isoDate: dateTBA ? null : raw.date,
    startsAt: dateTBA ? null : `${raw.date}T${hm(raw.start_time)}:00+08:00`,
    dateLabel,
    dateLong: dateTBA ? soon : en ? `${MONTHS_LONG_EN[m - 1]} ${d}, ${y}` : `${y} оны ${m} сарын ${d}`,
    dateShort: dateTBA ? soon : `${d} ${MONTHS_EN[m - 1]} ${y}`,
    weekday: dateTBA ? undefined : (en ? WEEKDAYS_EN : WEEKDAYS)[new Date(Date.UTC(y, m - 1, d)).getUTCDay()],
    timeLabel,
    when: dateTBA ? soon : `${dateLabel} · ${timeLabel}`,
    venue: en ? VENUE.en : VENUE.mn,
    address: "",
    map: { embed: VENUE.embed, link: VENUE.link },
    // Бүтэн /event/ хариу (хөтөлбөр, FAQ...) ирсэн ч зөвхөн хэрэгтэй талбаруудыг client руу дамжуулна.
    raw: {
      name: raw.name,
      date: raw.date,
      start_time: raw.start_time,
      end_time: raw.end_time,
      date_tba: raw.date_tba,
    },
  };
}

/** Серверээс монголоор ирсэн EventInfo-г сонгосон хэлээр. */
export const localizeEvent = (event: EventInfo, lang: Lang): EventInfo =>
  lang === "mn" ? event : toEventInfo(event.raw, lang);

/** Backend-тэй холбогдож чадахгүй үед (жишээ нь build үед) харагдах утга. */
export const FALLBACK_EVENT = toEventInfo({
  name: EVENT_NAME,
  date: "2027-01-17",
  start_time: "12:00:00",
  end_time: "18:00:00",
  date_tba: false,
});

export const ORGANIZER = "Цахирмаа Хавар НҮТББ";
export const ORGANIZER_EN = "Tsakhirmaa Haru NGO";

/** Canonical домэйн (www биш). nginx www → энэ рүү 301 хийнэ. */
export const SITE_URL = "https://tsahirmaa-haru.com";

/** Hero постер дээр харагдах сайтын хаяг. */
export const SITE_LABEL = "tsahirmaa-haru.com/xmas2026";
export const COPYRIGHT = `© 2026 ${ORGANIZER}`;
export const COPYRIGHT_EN = `© 2026 ${ORGANIZER_EN}`;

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
  { href: "/contest/cosplay", label: "Косплей тэмцээн", label_en: "Cosplay contest" },
  { href: "/#program", label: "Хөтөлбөр", label_en: "Program" },
  { href: "/#venue", label: "Байршил", label_en: "Location" },
  { href: "/faq", label: "Асуулт хариулт", label_en: "FAQ" },
  // «Бидний тухай» түр нуусан — ABOUT_ENABLED-ийг true болгоход буцаж гарна.
  ...(ABOUT_ENABLED ? [{ href: "/about", label: "Бидний тухай", label_en: "About us" } as const] : []),
] as const;
