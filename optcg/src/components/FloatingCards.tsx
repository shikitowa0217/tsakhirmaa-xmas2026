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
import op09004 from "./cards/op09-004.webp";
import op09118 from "./cards/op09-118.webp";
import op09119 from "./cards/op09-119.webp";
import op10119 from "./cards/op10-119.webp";
import op11118 from "./cards/op11-118.webp";
import op11119 from "./cards/op11-119.webp";
import op13028 from "./cards/op13-028.webp";
import op13042 from "./cards/op13-042.webp";
import op13064 from "./cards/op13-064.webp";
import op14009 from "./cards/op14-009.webp";
import op14119 from "./cards/op14-119.webp";
import op14120 from "./cards/op14-120.webp";
import op15118 from "./cards/op15-118.webp";
import op16119 from "./cards/op16-119.webp";
import op17005 from "./cards/op17-005.webp";
import op17118 from "./cards/op17-118.webp";
import op17119 from "./cards/op17-119.webp";
import op18065 from "./cards/op18-065.webp";
import op18118 from "./cards/op18-118.webp";
import op18119 from "./cards/op18-119.webp";
import s from "./FloatingCards.module.css";

/** Тал бүрд ээлжлэн эргэх картууд. Тэмцээнд хориотой Block 1 карт оруулахгүй. Нэг талд дор хаяж 3 карт байна. */
const LEFT = [
  op18118, op09004, op14119, op15118, op13064, op11119, op17005, op10119,
  op17119, op18065, eb02061, eb01046, eb01009, eb01057, eb01018, eb01015,
];
const RIGHT = [
  op09118, op14009, op17118, op11118, op16119, op13028, op14120, op18119,
  op09119, op13042, eb01012, eb01061, eb01051, eb01060, eb01048, eb01038,
];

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
