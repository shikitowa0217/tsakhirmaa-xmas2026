import type { FileType, MaterialSlot } from "./api";

/** Backend apps/contest/materials.py-ийн FILE_TYPES-тэй ижил дараалал, нэр. */
export const FILE_TYPE_LABELS: Record<FileType, string> = {
  audio: "Аудио",
  video: "Видео",
  document: "Баримт бичиг",
  image: "Зураг",
};
export const FILE_TYPES = Object.keys(FILE_TYPE_LABELS) as FileType[];

const ICONS: Record<FileType, string> = { audio: "🎵", video: "🎬", document: "📄", image: "🖼️" };

export const slotIcon = (types: FileType[]) => ICONS[types[0]] ?? "📎";

/** «Аудио, Видео · 150MB хүртэл» */
export const slotHint = (slot: Pick<MaterialSlot, "types" | "max_mb">) =>
  `${slot.types.map((t) => FILE_TYPE_LABELS[t]).join(", ")} · ${slot.max_mb}MB хүртэл`;

/** Сайтын текстэд: «Үзүүлбэрийн ая / бичлэг, Зохиол». Хэсэггүй бол «материал». */
export const slotsLabel = (slots: MaterialSlot[]) => slots.map((s) => s.label).join(", ") || "Материал";

const MB = 1024 * 1024;

/** Файлыг сонгоход шалгана (backend мөн шалгадаг). Алдаагүй бол null. */
export function checkFile(slot: MaterialSlot, file: File): string | null {
  const ext = file.name.includes(".") ? `.${file.name.split(".").pop()!.toLowerCase()}` : "";
  if (!slot.extensions.includes(ext)) return `Зөвшөөрөгдөх төрөл: ${slot.extensions.join(", ")}`;
  if (file.size > slot.max_mb * MB)
    return `Файл ${(file.size / MB).toFixed(1)}MB байна — ${slot.max_mb}MB-аас ихгүй байх ёстой.`;
  return null;
}
