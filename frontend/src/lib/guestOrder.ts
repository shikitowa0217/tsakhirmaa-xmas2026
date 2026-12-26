"use client";

import { useCallback, useEffect, useState } from "react";
import { api, ApiError, type NewGuestOrder, type TicketOrder } from "./api";

/** Нэвтрэхгүйгээр хийсэн сүүлийн захиалгын нууц токен: хуудсыг дахин нээхэд төлбөр, QR тасалбар нь үлдэнэ. */
const STORAGE_KEY = "xmas2026.guestOrder";

// localStorage хаалттай (private mode г.м.) үед захиалга хуудас хаагдтал л үлдэнэ.
function readToken(): string | null {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

function storeToken(token: string | null) {
  try {
    if (token) localStorage.setItem(STORAGE_KEY, token);
    else localStorage.removeItem(STORAGE_KEY);
  } catch {
    /* ignore */
  }
}

export const fetchGuestOrder = (token: string) => api<TicketOrder>(`/tickets/guest/orders/${token}/`);

export type GuestOrderState =
  | { status: "loading" | "failed" | "none" }
  | { status: "found"; token: string; order: TicketOrder };

/** Энэ төхөөрөмж дээр нэвтрэхгүйгээр хийсэн захиалга. */
export function useGuestOrder() {
  const [state, setState] = useState<GuestOrderState>({ status: "loading" });

  const clear = useCallback(() => {
    storeToken(null);
    setState({ status: "none" });
  }, []);

  const reload = useCallback(async () => {
    const token = readToken();
    if (!token) return clear();
    try {
      const order = await fetchGuestOrder(token);
      setState({ status: "found", token, order });
    } catch (e) {
      // Сүлжээний алдаанд токеныг устгахгүй — төлсөн тасалбар нь алга болохгүй.
      if (e instanceof ApiError && e.status === 404) clear();
      else setState({ status: "failed" });
    }
  }, [clear]);

  useEffect(() => {
    // localStorage зөвхөн browser дээр байдаг тул mount болсны дараа сэргээнэ.
    void Promise.resolve().then(reload);
  }, [reload]);

  const start = useCallback(({ guest_token, ...order }: NewGuestOrder) => {
    storeToken(guest_token);
    setState({ status: "found", token: guest_token, order });
  }, []);

  const update = useCallback((order: TicketOrder) => {
    setState((prev) => (prev.status === "found" ? { ...prev, order } : prev));
  }, []);

  return { state, start, update, reload, clear };
}
