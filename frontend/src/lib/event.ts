export const BASE_PATH = process.env.NEXT_PUBLIC_BASE_PATH ?? "";

/** Backend API-ийн угтвар (nginx дээр /xmas2026/api → Django). */
export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? `${BASE_PATH}/api`;

export const img = (name: string) => `${BASE_PATH}/images/${name}`;

export const SOON = "Тун удахгүй";

/**
 * Зарлагдаагүй мэдээлэл сайт даяар «Тун удахгүй» гэж харагдана.
 * Зарлахдаа доорх утгуудыг шинэчлээд false болгоно.
 */
export const DATE_TBA = false;
export const VENUE_TBA = false;

const ANNOUNCED = {
  dateLabel: "2027.01.17",
  dateLong: "2027 оны 1 сарын 17",
  weekday: "Ням",
  venue: "МҮЭСТО, Их танхим",
  /** Дэлгэрэнгүй хаяг — хоосон бол «Байршил» хэсэгт харагдахгүй. */
  address: "",
};

const TIME_LABEL = "12:00 – 18:00";

export const EVENT = {
  name: "Cosplay X-Mas with Tsakhirmaa",
  dateLabel: DATE_TBA ? SOON : ANNOUNCED.dateLabel,
  dateLong: DATE_TBA ? SOON : ANNOUNCED.dateLong,
  weekday: DATE_TBA ? undefined : ANNOUNCED.weekday,
  timeLabel: TIME_LABEL,
  /** Огноо · цаг — зарлагдаагүй үед зөвхөн «Тун удахгүй». */
  when: DATE_TBA ? SOON : `${ANNOUNCED.dateLabel} · ${TIME_LABEL}`,
  venue: VENUE_TBA ? SOON : ANNOUNCED.venue,
  address: VENUE_TBA ? SOON : ANNOUNCED.address,
} as const;

/**
 * Google Maps (embed болон дарахад нээгдэх холбоос). null бол газрын зураг харагдахгүй.
 * Тохируулахдаа: { embed: "https://www.google.com/maps/embed?pb=...", link: "https://maps.app.goo.gl/..." }
 */
export const MAP: { embed: string; link: string } | null = {
  // МҮЭСТО
  embed:
    "https://www.google.com/maps/embed?pb=!1m18!1m12!1m3!1d562.1722526496435!2d106.89441602418165!3d47.91400012422342!2m3!1f0!2f0!3f0!3m2!1i1024!2i768!4f13.1!3m3!1m2!1s0x5d9692561b2befef%3A0xcebd6657d01d56fb!2z0JzSrtCt0KHQotCe!5e0!3m2!1sen!2smn!4v1795895159400!5m2!1sen!2smn",
  link: "https://maps.google.com/?cid=14897175669751240443",
};

export const ORGANIZER = "Цахирмаа Хавар НҮТББ";

/** Hero постер дээр харагдах мэдээлэл. */
export const POSTER = {
  date: "17 Jan 2027",
  dateTime: "2027-01-17",
  url: "tsahirmaa-haru.com/xmas2026",
} as const;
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
  { href: "/#faq", label: "Асуулт хариулт" },
  // «Бидний тухай» түр нуусан — ABOUT_ENABLED-ийг true болгоход буцаж гарна.
  ...(ABOUT_ENABLED ? [{ href: "/about", label: "Бидний тухай" } as const] : []),
] as const;
