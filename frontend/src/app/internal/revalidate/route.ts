import { timingSafeEqual } from "node:crypto";
import { revalidateTag } from "next/cache";
import { EVENT_TAG } from "@/lib/eventServer";

/**
 * Django админаас агуулга хадгалагдахад (backend apps/events/live.py) дуудагдана — Docker сүлжээгээр
 * http://frontend:3000/xmas2026/internal/revalidate. nginx энэ замыг гаднаас хаадаг (404).
 * REVALIDATE_SECRET тохируулсан бол X-Revalidate-Secret толгой таарах ёстой.
 */
export async function POST(request: Request) {
  const secret = process.env.REVALIDATE_SECRET;
  if (secret) {
    const given = Buffer.from(request.headers.get("x-revalidate-secret") ?? "");
    const want = Buffer.from(secret);
    if (given.length !== want.length || !timingSafeEqual(given, want)) {
      return Response.json({ revalidated: false }, { status: 403 });
    }
  }
  // Гаднаас (webhook) дуудагдаж буй тул updateTag ашиглах боломжгүй — хуучин утгыг огт өгөхгүй.
  revalidateTag(EVENT_TAG, { expire: 0 });
  return Response.json({ revalidated: true, now: Date.now() });
}
