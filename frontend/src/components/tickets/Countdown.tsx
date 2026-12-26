"use client";

import { useSyncExternalStore } from "react";
import { useLang } from "@/lib/lang";

const TICK_MS = 1000;

const secondsUntil = (deadline: number) => Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
const hasPassed = (deadline: number) => Date.now() >= deadline;

function everySecond(onTick: () => void) {
  const timer = setInterval(onTick, TICK_MS);
  return () => clearInterval(timer);
}

/** `read(deadline)`-ийг секунд тутам, мөн нуугдсан хуудас буцаж харагдах үед шууд дахин бодно. */
function useTicking<T extends number | boolean>(read: (deadline: number) => T, deadline: number): T {
  const readNow = () => read(deadline);
  return useSyncExternalStore(everySecond, readNow, readNow);
}

export const useHasPassed = (deadline: number) => useTicking(hasPassed, deadline);

/** Үлдсэн хугацаа: «11 цаг 59 мин 30 сек», цаг дутуу бол «10 мин 33 сек». */
export default function Countdown({ deadline }: { deadline: number }) {
  const { t: tr } = useLang();
  const left = useTicking(secondsUntil, deadline);
  const hours = Math.floor(left / 3600);
  const minutes = Math.floor(left / 60) % 60;
  const seconds = left % 60;

  return (
    <time role="timer" style={{ fontVariantNumeric: "tabular-nums" }}>
      {hours > 0 && `${hours} ${tr("цаг", "h")} `}
      {minutes} {tr("мин", "min")} {String(seconds).padStart(2, "0")} {tr("сек", "sec")}
    </time>
  );
}
