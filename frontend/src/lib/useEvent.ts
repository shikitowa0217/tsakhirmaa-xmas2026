"use client";

import { useEffect, useState } from "react";
import { api, type EventData } from "./api";
import { toEventInfo, type EventInfo } from "./event";

// Landing-ийн хэд хэдэн хэсэг нэг өгөгдлийг ашиглах тул хүсэлтийг нэг удаа илгээнэ.
let cache: Promise<EventData> | null = null;

export function refreshEvent() {
  cache = null;
}

export function useEvent() {
  const [data, setData] = useState<EventData | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let alive = true;
    cache ??= api<EventData>("/event/");
    cache
      .then((d) => alive && setData(d))
      .catch(() => {
        cache = null;
        if (alive) setError(true);
      });
    return () => {
      alive = false;
    };
  }, []);

  return { data, error };
}

/** Client талд өдөрлөгийн мэдээлэл (огноо, байршил). Ачаалж дуустал null. */
export function useEventInfo(): EventInfo | null {
  const { data } = useEvent();
  return data ? toEventInfo(data) : null;
}
