import type { FileType, MaterialSlot } from "./api";
import type { Lang } from "./lang";

/** Backend apps/contest/materials.py-ийн FILE_TYPES-тэй ижил дараалал, нэр. */
export const FILE_TYPE_LABELS: Record<FileType, string> = {
  audio: "Аудио",
  video: "Видео",
  document: "Баримт бичиг",
  image: "Зураг",
};
const FILE_TYPE_LABELS_EN: Record<FileType, string> = {
  audio: "Audio",
  video: "Video",
  document: "Document",
  image: "Image",
};
export const FILE_TYPES = Object.keys(FILE_TYPE_LABELS) as FileType[];

const ICONS: Record<FileType, string> = { audio: "🎵", video: "🎬", document: "📄", image: "🖼️" };

export const slotIcon = (types: FileType[]) => ICONS[types[0]] ?? "📎";

/** «Аудио, Видео · 500MB хүртэл» */
export const slotHint = (slot: Pick<MaterialSlot, "types" | "max_mb">, lang: Lang) =>
  lang === "en"
    ? `${slot.types.map((t) => FILE_TYPE_LABELS_EN[t]).join(", ")} · up to ${slot.max_mb}MB`
    : `${slot.types.map((t) => FILE_TYPE_LABELS[t]).join(", ")} · ${slot.max_mb}MB хүртэл`;

/** Файлын хэсгийн нэр сонгосон хэлээр (англи нэргүй бол монгол). */
export const slotName = (slot: { label: string; label_en?: string }, lang: Lang) =>
  (lang === "en" && slot.label_en) || slot.label;

/** Сайтын текстэд: «Үзүүлбэрийн ая / бичлэг, Зохиол». Хэсэггүй бол «материал». */
export const slotsLabel = (slots: MaterialSlot[], lang: Lang) =>
  slots.map((s) => slotName(s, lang)).join(", ") || (lang === "en" ? "Materials" : "Материал");

const MB = 1024 * 1024;

export const fileMB = (bytes: number) => (bytes / MB).toFixed(1);

/** Файлыг сонгоход шалгана (backend мөн шалгадаг). Алдаагүй бол null. Орчуулга: lib/messages.ts. */
export function checkFile(slot: MaterialSlot, file: File): string | null {
  const ext = file.name.includes(".") ? `.${file.name.split(".").pop()!.toLowerCase()}` : "";
  if (!slot.extensions.includes(ext)) return `Зөвшөөрөгдөх төрөл: ${slot.extensions.join(", ")}`;
  if (file.size > slot.max_mb * MB)
    return `Файл ${fileMB(file.size)}MB байна — ${slot.max_mb}MB-аас ихгүй байх ёстой.`;
  return null;
}
