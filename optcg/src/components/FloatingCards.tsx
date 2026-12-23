"use client";

import Image, { type StaticImageData } from "next/image";
import { useEffect, useRef, useState } from "react";
import eb01009 from "./cards/eb01-009.webp";
import eb01012 from "./cards/eb01-012.webp";
import eb01015 from "./cards/eb01-015.webp";
import eb01018 from "./cards/eb01-018.webp";
import eb01038 from "./cards/eb01-038.webp";
import eb01046 from "./cards/eb01-046.webp";
import eb01048 from "./cards/eb01-048.webp";
import eb01051 from "./cards/eb01-051.webp";
import eb01057 from "./cards/eb01-057.webp";
import eb01060 from "./cards/eb01-060.webp";
import eb01061 from "./cards/eb01-061.webp";
import eb02061 from "./cards/eb02-061.webp";
import op01039 from "./cards/op01-039.webp";
import op01055 from "./cards/op01-055.webp";
import op02005 from "./cards/op02-005.webp";
import op02068 from "./cards/op02-068.webp";
import op03008 from "./cards/op03-008.webp";
import op03044 from "./cards/op03-044.webp";
import op03048 from "./cards/op03-048.webp";
import op03072 from "./cards/op03-072.webp";
import s from "./FloatingCards.module.css";

/** Тал бүрд ээлжлэн эргэх картууд. Нэг талд дор хаяж 3 карт байна. */
const LEFT = [eb02061, eb01046, op03008, eb01009, eb01057, op02005, eb01018, op03072, eb01015, op01055];
const RIGHT = [eb01012, op02068, eb01061, op03048, eb01051, eb01060, op01039, eb01048, op03044, eb01038];

/** Хоёр тал ээлжилж солигдох тул карт бүр үүнээс 2 дахин удаан харагдана */
const TICK_MS = 3000;

/** Бүртгэлийн хэсгийн хоёр талд хөвөх картууд (зөвхөн чимэглэл). */
export default function FloatingCards() {
  const box = useRef<HTMLDivElement>(null);
  const [tick, setTick] = useState(0);

  // Дэлгэцэд харагдаж байх үед л солино; хөдөлгөөн багасгасан хүнд солихгүй
  useEffect(() => {
    if (!box.current || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let timer: number | undefined;
    const observer = new IntersectionObserver(([entry]) => {
      clearInterval(timer);
      if (entry.isIntersecting) timer = window.setInterval(() => setTick((n) => n + 1), TICK_MS);
    });
    observer.observe(box.current);
    return () => {
      observer.disconnect();
      clearInterval(timer);
    };
  }, []);

  return (
    <div ref={box} className={s.cards} aria-hidden="true">
      <Card side={s.left} cards={LEFT} step={Math.ceil(tick / 2)} />
      <Card side={s.right} cards={RIGHT} step={Math.floor(tick / 2)} />
    </div>
  );
}

function Card({ side, cards, step }: { side: string; cards: StaticImageData[]; step: number }) {
  const at = (i: number) => cards[(i + cards.length) % cards.length];
  // Дараагийн картыг нуугдмал байдлаар урьдчилж ачаална
  const faces = [
    ...(step > 0 ? [{ card: at(step - 1), state: s.out }] : []),
    { card: at(step), state: step > 0 ? s.in : "" },
    { card: at(step + 1), state: s.next },
  ];
  return (
    <div className={`${s.card} ${side}`}>
      <div className={s.float}>
        {faces.map(({ card, state }) => (
          <Image key={card.src} src={card} alt="" unoptimized className={`${s.face} ${state}`} />
        ))}
      </div>
    </div>
  );
}
