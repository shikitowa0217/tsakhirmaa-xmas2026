"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError, errorText } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export type Page<T> = { count: number; next: string | null; previous: string | null; results: T[] };

/** Админ API-аас өгөгдөл татах. `path` өөрчлөгдөхөд дахин татна. */
export function useAdmin<T>(path: string | null) {
  const { authApi } = useAuth();
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [version, setVersion] = useState(0);

  useEffect(() => {
    if (!path) return;
    let cancelled = false;
    const load = async () => {
      setLoading(true);
      try {
        const res = await authApi<T>(path);
        if (!cancelled) {
          setData(res);
          setError("");
        }
      } catch (e) {
        if (!cancelled) setError(e instanceof ApiError ? (errorText(e.errors.detail) ?? "Алдаа гарлаа.") : "Алдаа гарлаа.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    void load();
    return () => {
      cancelled = true;
    };
    // authApi нь token шинэчлэгдэхэд өөрчлөгддөг тул dependency-д оруулахгүй.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, version]);

  const reload = useCallback(() => setVersion((v) => v + 1), []);
  return { data, setData, error, loading, reload };
}

/** API алдааг нэг мөр текст болгоно (талбарын алдааг ч багтаана). */
export function apiMessage(e: unknown): string {
  if (!(e instanceof ApiError)) return "Алдаа гарлаа.";
  const msgs: string[] = [];
  for (const [k, v] of Object.entries(e.errors)) {
    const t = errorText(v) ?? (Array.isArray(v) ? v.map((x) => (typeof x === "string" ? x : "")).join(" ") : "");
    if (t) msgs.push(k === "detail" || k === "non_field_errors" ? t : `${k}: ${t}`);
  }
  return msgs.join(" · ") || "Алдаа гарлаа.";
}

export function qs(params: Record<string, string | number | undefined | null>) {
  const u = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== "") u.set(k, String(v));
  const s = u.toString();
  return s ? `?${s}` : "";
}
