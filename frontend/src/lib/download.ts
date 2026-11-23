import { API_URL } from "./event";

/**
 * Тэмцээний ая/бичлэг, зохиолыг browser-ийн ердийн татах байдлаар татна.
 *
 * API нь Bearer token шаарддаг тул эхлээд богино хугацаатай token авна (`getJson`-оор, нэвтэрсэн хүсэлт),
 * дараа нь token-той холбоосыг нээнэ. Файл санах ойд бүхэлдээ ачаалагдахгүй, browser progress-ийг харуулна.
 */
export async function downloadMaterial(
  getJson: <T>(path: string) => Promise<T>,
  regId: number,
  kind: "audio" | "script",
) {
  const { token } = await getJson<{ token: string }>(`/contest/registrations/${regId}/materials/${kind}/link/`);
  const link = document.createElement("a");
  // Content-Disposition: attachment тул хуудаснаас шилжихгүй, шууд татаж эхэлнэ.
  link.href = `${API_URL}/contest/materials/file/${encodeURIComponent(token)}/`;
  document.body.appendChild(link);
  link.click();
  link.remove();
}
