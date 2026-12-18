"use client";

import { useEffect, useState } from "react";
import { api, type EventData } from "./api";
import { toEventInfo, type EventInfo } from "./event";
import { useLang } from "./lang";

// Landing-ийн хэд хэдэн хэсэг нэг өгөгдлийг ашиглах тул хүсэлтийг нэг удаа илгээнэ.
let cache: Promise<EventData> | null = null;
// Ачаалагдсан бүх useEvent — refreshEvent()-ээр шинэ өгөгдөл татуулна.
const listeners = new Set<() => void>();

/**
 * Cache-ийг хаяж, нээлттэй байгаа бүх хэсгийг дахин татуулна (админ хадгалсны дараа,
 * LiveUpdates шинэ хувилбар илрүүлэхэд). Татаж дуустал хуучин өгөгдөл харагдсаар байна.
 */
export function refreshEvent() {
  cache = null;
  listeners.forEach((fn) => fn());
}

export function useEvent() {
  const [data, setData] = useState<EventData | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let alive = true;
    let loaded = false;
    const load = () => {
      const p = (cache ??= api<EventData>("/event/"));
      p.then((d) => {
        // Хуучин хүсэлтийн хариу шинийх дээр дарж бичихгүй.
        if (alive && cache === p) {
          loaded = true;
          setData(d);
          setError(false);
        }
      }).catch(() => {
        if (cache === p) cache = null;
        // Дахин татахад алдаа гарвал өмнөх өгөгдлөө харуулсаар байна.
        if (alive && !loaded) setError(true);
      });
    };
    load();
    listeners.add(load);
    return () => {
      alive = false;
      listeners.delete(load);
    };
  }, []);

  return { data, error };
}

/** Client талд өдөрлөгийн мэдээлэл (огноо, байршил). Ачаалж дуустал null. */
export function useEventInfo(): EventInfo | null {
  const { data } = useEvent();
  const { lang } = useLang();
  return data ? toEventInfo(data, lang) : null;
}
