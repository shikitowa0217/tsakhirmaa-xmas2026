"use client";

import { useState } from "react";
import { money } from "@/lib/format";
import styles from "./IncomeChart.module.css";

export type DayPoint = { date: string; ticket: number; contest: number };

// Хар хөх дэвсгэр дээр validate_palette.js-ээр шалгасан 2 өнгө.
const SERIES = [
  { key: "ticket", label: "Тасалбар", color: "#b98a12" },
  { key: "contest", label: "Тэмцээн", color: "#4a8ae8" },
] as const;

function niceMax(v: number) {
  if (v <= 0) return 100000;
  const pow = 10 ** Math.floor(Math.log10(v));
  const n = v / pow;
  return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10) * pow;
}

const short = (n: number) => (n >= 1_000_000 ? `${n / 1_000_000}сая` : n >= 1000 ? `${n / 1000}мян` : `${n}`);

/** Сүүлийн 30 хоногийн өдөр тутмын баталгаажсан орлого (stacked bar). */
export default function IncomeChart({ data }: { data: DayPoint[] }) {
  const [hover, setHover] = useState<number | null>(null);
  const max = niceMax(Math.max(...data.map((d) => d.ticket + d.contest)));
  const ticks = [1, 0.75, 0.5, 0.25, 0].map((f) => max * f);
  const h = hover !== null ? data[hover] : null;

  return (
    <figure className={styles.fig}>
      <figcaption className={styles.head}>
        <span className={styles.title}>Өдөр тутмын орлого · сүүлийн 30 хоног</span>
        <span className={styles.legend}>
          {SERIES.map((s) => (
            <span key={s.key}>
              <i style={{ background: s.color }} />
              {s.label}
            </span>
          ))}
        </span>
      </figcaption>

      <div className={styles.plot}>
        <div className={styles.axis} aria-hidden="true">
          {ticks.map((t) => (
            <span key={t}>{short(t)}</span>
          ))}
        </div>
        <div className={styles.area} onMouseLeave={() => setHover(null)}>
          <div className={styles.grid} aria-hidden="true">
            {ticks.map((t) => (
              <span key={t} />
            ))}
          </div>
          <div className={styles.bars} role="img" aria-label="Өдөр тутмын орлогын график">
            {data.map((d, i) => {
              const total = d.ticket + d.contest;
              return (
                <div
                  key={d.date}
                  className={`${styles.col} ${hover === i ? styles.active : ""}`}
                  onMouseEnter={() => setHover(i)}
                  onFocus={() => setHover(i)}
                  tabIndex={0}
                  aria-label={`${d.date}: тасалбар ${money(d.ticket)}, тэмцээн ${money(d.contest)}`}
                >
                  <div className={styles.stack} style={{ height: `${(total / max) * 100}%` }}>
                    {total > 0 &&
                      [...SERIES].reverse().map((s) => {
                        const v = d[s.key];
                        return v > 0 ? (
                          <span key={s.key} style={{ flexGrow: v, background: s.color }} />
                        ) : null;
                      })}
                  </div>
                </div>
              );
            })}
          </div>
          {h && hover !== null && (
            <div
              className={styles.tip}
              style={{ left: `${((hover + 0.5) / data.length) * 100}%` }}
              data-flip={hover > data.length * 0.7 ? "" : undefined}
            >
              <strong>{h.date}</strong>
              {SERIES.map((s) => (
                <span key={s.key}>
                  <i style={{ background: s.color }} />
                  {s.label}
                  <b>{money(h[s.key])}</b>
                </span>
              ))}
              <span className={styles.tipTotal}>
                Нийт <b>{money(h.ticket + h.contest)}</b>
              </span>
            </div>
          )}
        </div>
      </div>
      <div className={styles.xaxis} aria-hidden="true">
        <span>{data[0]?.date.slice(5)}</span>
        <span>{data[Math.floor(data.length / 2)]?.date.slice(5)}</span>
        <span>{data[data.length - 1]?.date.slice(5)}</span>
      </div>
    </figure>
  );
}
