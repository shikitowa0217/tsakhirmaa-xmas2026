import { cacheLife, cacheTag } from "next/cache";
import { BASE_PATH, FALLBACK_EVENT, toEventInfo, type EventInfo, type EventRaw } from "./event";

// Server талаас Django руу шууд хандана (Docker-т http://backend:8000).
const BACKEND_URL = process.env.BACKEND_URL ?? "http://localhost:8000";

/** Админаас хадгалахад Django энэ tag-ийг хүчингүй болгоно (app/internal/revalidate/route.ts). */
export const EVENT_TAG = "event";

/**
 * Өдөрлөгийн мэдээлэл (огноо, цаг, байршил, газрын зураг). Админаас засахад шууд шинэчлэгдэнэ
 * (tag-аар). Тэр дохио ирээгүй тохиолдолд ч cacheLife("minutes")-ээр 1 минутын дотор.
 * Backend холбогдохгүй бол FALLBACK_EVENT.
 */
export async function getEvent(): Promise<EventInfo> {
  "use cache";
  cacheLife("minutes");
  cacheTag(EVENT_TAG);
  try {
    const res = await fetch(`${BACKEND_URL}${BASE_PATH}/api/event/`, {
      headers: { Accept: "application/json" },
      signal: AbortSignal.timeout(5000),
    });
    if (!res.ok) throw new Error(`event API ${res.status}`);
    return toEventInfo((await res.json()) as EventRaw);
  } catch (err) {
    // Сайт ажилласаар байх ч, admin-ий өөрчлөлт харагдахгүй байгаа шалтгааныг log-д үлдээнэ.
    console.error(`[event] ${BACKEND_URL} -с уншиж чадсангүй, нөөц утга харуулна:`, err);
    return FALLBACK_EVENT;
  }
}
