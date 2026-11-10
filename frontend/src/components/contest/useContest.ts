"use client";

import { useCallback, useEffect, useState } from "react";
import { api, ApiError, errorText, type Contest, type ContestRegistration } from "@/lib/api";
import { useAuth } from "@/lib/auth";

/** Тэмцээний нийтийн мэдээлэл. */
export function useContest(slug: string) {
  const [contest, setContest] = useState<Contest | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Contest[]>("/contest/")
      .then((list) => {
        const found = list.find((c) => c.slug === slug);
        if (found) setContest(found);
        else setError("Тэмцээн олдсонгүй.");
      })
      .catch((e: ApiError) => setError(errorText(e.errors.detail) ?? "Мэдээлэл ачаалж чадсангүй."));
  }, [slug]);

  return { contest, error };
}

/** Нэвтэрсэн хэрэглэгчийн энэ тэмцээн дэх идэвхтэй бүртгэл, мөн хамгийн сүүлд цуцлагдсан бүртгэл. */
export function useMyRegistration(slug: string) {
  const { user, ready, authApi } = useAuth();
  const [registration, setRegistration] = useState<ContestRegistration | null>(null);
  const [cancelled, setCancelled] = useState<ContestRegistration | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [version, setVersion] = useState(0);

  useEffect(() => {
    if (!ready) return;
    let stale = false;
    const load = async () => {
      if (!user) {
        if (!stale) {
          setRegistration(null);
          setCancelled(null);
          setLoaded(true);
        }
        return;
      }
      try {
        const list = (await authApi<ContestRegistration[]>("/contest/my/")).filter((r) => r.contest_slug === slug);
        if (!stale) {
          // Жагсаалт шинээс хуучин руу эрэмбэлэгдсэн.
          setRegistration(list.find((r) => r.status !== "cancelled") ?? null);
          setCancelled(list.find((r) => r.status === "cancelled") ?? null);
        }
      } catch {
        if (!stale) setRegistration(null);
      } finally {
        if (!stale) setLoaded(true);
      }
    };
    void load();
    return () => {
      stale = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, user?.id, slug, version]);

  const reload = useCallback(() => setVersion((v) => v + 1), []);
  return { registration, cancelled, setRegistration, loaded: ready && loaded, reload };
}
