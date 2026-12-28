"use client";

import type { TicketType } from "@/lib/api";
import { dateTime, money } from "@/lib/format";
import { useLang } from "@/lib/lang";
import t from "./TicketTypeCard.module.css";

export const canBuy = (type: TicketType) => type.is_on_sale && !type.sold_out;

/** Нэг төрлийн тасалбар: нэр, тайлбар, үнэ, тоо сонгох товч. */
export default function TicketTypeCard({
  type,
  quantity,
  onChange,
}: {
  type: TicketType;
  quantity: number;
  onChange: (quantity: number) => void;
}) {
  const { t: tr } = useLang();
  const name = tr(type.name, type.name_en);
  const isDiscounted = type.original_price !== null && type.original_price > type.price;
  const available = canBuy(type);

  return (
    <article className={`${t.card} ${quantity > 0 ? t.selected : ""} ${available ? "" : t.unavailable}`}>
      <header className={t.head}>
        <h2>{name}</h2>
        {isDiscounted && <span className={t.badge}>−{Math.round((1 - type.price / type.original_price!) * 100)}%</span>}
      </header>

      {type.description && <p className={t.desc}>{tr(type.description, type.description_en)}</p>}
      <p className={t.meta}>
        {type.people_per_ticket > 1 && (
          <span>{tr(`1 тасалбар — ${type.people_per_ticket} хүн`, `1 ticket — ${type.people_per_ticket} people`)}</span>
        )}
        {available && <span>{tr(`Худалдаа ${dateTime(type.sales_end)} хүртэл`, `On sale until ${dateTime(type.sales_end)}`)}</span>}
      </p>

      <footer className={t.foot}>
        <span className={t.price}>
          {isDiscounted && <s>{money(type.original_price)}</s>}
          <strong>{money(type.price)}</strong>
          {available && type.discount_end && (
            <span className={t.until}>
              {tr(`Хямдрал ${dateTime(type.discount_end)} хүртэл`, `Discount until ${dateTime(type.discount_end)}`)}
            </span>
          )}
        </span>
        {available ? (
          <QuantityStepper label={name} value={quantity} max={type.max_per_order} onChange={onChange} />
        ) : (
          <span className={t.soldOut}>{tr("Дууссан", "Sold out")}</span>
        )}
      </footer>
    </article>
  );
}

function QuantityStepper({
  label,
  value,
  max,
  onChange,
}: {
  label: string;
  value: number;
  max: number;
  onChange: (value: number) => void;
}) {
  const { t: tr } = useLang();
  return (
    <div className={t.stepper} role="group" aria-label={`${label} — ${tr("тоо ширхэг", "quantity")}`}>
      <button type="button" onClick={() => onChange(value - 1)} disabled={value <= 0} aria-label={tr("Хасах", "Decrease")}>
        −
      </button>
      <span aria-live="polite">{value}</span>
      <button type="button" onClick={() => onChange(value + 1)} disabled={value >= max} aria-label={tr("Нэмэх", "Increase")}>
        +
      </button>
    </div>
  );
}
