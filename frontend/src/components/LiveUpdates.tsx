"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef } from "react";
import { API_URL } from "@/lib/event";
import { refreshEvent } from "@/lib/useEvent";

/** Нээлттэй таб хэр давтамжтай шалгах. Endpoint нь throttle-гүй, хоёр жижиг query хийдэг. */
const POLL_MS = 20_000;

/**
 * Админы өөрчлөлтийг нээлттэй хуудсанд шууд харуулна (backend apps/events/live.py).
 *
 * /api/event/version/-ийг таб харагдаж байх үед асууж, хувилбар өөрчлөгдвөл (хугацаатай хямдрал эхлэх, дуусахад ч):
 *  - client хэсгүүд (хөтөлбөр, FAQ, тасалбар, удирдамж) — refreshEvent()
 *  - server хэсгүүд (hero, header, footer, байршил) — router.refresh()
 * router.refresh() зөвхөн одоогийн замын client cache-ийг цэвэрлэдэг тул өөрчлөлтийн өмнө
 * prefetch хийгдсэн бусад замд шилжихэд тэднийг нэг удаа дахин татна.
 */
export default function LiveUpdates() {
  const router = useRouter();
  const pathname = usePathname();
  const version = useRef<number | null>(null);
  // Сүүлийн өөрчлөлтөөс хойш шинэчилсэн замууд. null — энэ session-д өөрчлөлт гараагүй.
  const fresh = useRef<Set<string> | null>(null);
  const path = useRef(pathname);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    let inflight = false;

    const check = async () => {
      if (inflight || document.visibilityState !== "visible") return;
      inflight = true;
      try {
        const res = await fetch(`${API_URL}/event/version/`, { cache: "no-store", headers: { Accept: "application/json" } });
        if (!res.ok) return;
        const { v } = (await res.json()) as { v: number };
        if (version.current !== null && v !== version.current) {
          fresh.current = new Set([path.current]);
          refreshEvent();
          router.refresh();
        }
        version.current = v;
      } catch {
        // Сүлжээ тасарсан — дараагийн удаа дахин оролдоно.
      } finally {
        inflight = false;
      }
    };

    const loop = () => {
      timer = setTimeout(async () => {
        await check();
        loop();
      }, POLL_MS);
    };

    // Буцаж табд ирэхэд хүлээлгүй шалгана.
    const onVisible = () => document.visibilityState === "visible" && check();

    check();
    loop();
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [router]);

  useEffect(() => {
    path.current = pathname;
    const seen = fresh.current;
    if (seen && !seen.has(pathname)) {
      seen.add(pathname);
      router.refresh();
    }
  }, [pathname, router]);

  return null;
}
