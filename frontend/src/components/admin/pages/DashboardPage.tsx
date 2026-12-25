"use client";

import Link from "next/link";
import IncomeChart, { type DayPoint } from "@/components/admin/IncomeChart";
import { a, Badge, PageHead, Stat } from "@/components/admin/ui";
import { useAdmin } from "@/components/admin/useAdmin";
import { dateTime, money } from "@/lib/format";

type Dashboard = {
  event: { name: string; date: string; venue: string; days_left: number };
  tickets: { id: number; name: string; price: number; limit: number; reserved: number; paid: number; used: number }[];
  /** paid/used — тасалбарын ширхэг; *_people — нэвтрэх хүний тоо */
  tickets_total: { limit: number; reserved: number; paid: number; used: number; paid_people: number; used_people: number };
  orders_pending: number;
  contests: { id: number; name: string; fee: number; has_registration: boolean; open: boolean; registered: number; paid: number; pending: number }[];
  revenue: { ticket: number; contest: number; qpay_surcharge: number; total: number };
  expenses: { total: number; uncategorized: number };
  bank: { unmatched: number; review: number; qpay_review: number; last_import: string | null };
  series: DayPoint[];
};

export default function DashboardPage() {
  const { data: d, error } = useAdmin<Dashboard>("/admin/dashboard/");
  if (error) return <p className={a.error}>{error}</p>;
  if (!d) return <p className={a.muted}>Ачаалж байна...</p>;

  const contestTotals = d.contests.reduce(
    (acc, c) => ({ registered: acc.registered + c.registered, paid: acc.paid + c.paid }),
    { registered: 0, paid: 0 },
  );
  const attention = d.bank.unmatched + d.bank.review;

  return (
    <>
      <PageHead
        title="Хянах самбар"
        sub={`${d.event.name} · ${d.event.date} · ${d.event.venue} · ${
          d.event.days_left >= 0 ? `${d.event.days_left} хоног үлдлээ` : "Өдөрлөг болж өнгөрсөн"
        }`}
      />

      <div className={a.grid}>
        <Stat
          label="Нийт орлого"
          value={money(d.revenue.total)}
          sub={`Тасалбар ${money(d.revenue.ticket)} · Тэмцээн ${money(d.revenue.contest)}${d.revenue.qpay_surcharge ? ` · QPay нэмэгдэл ${money(d.revenue.qpay_surcharge)}` : ""}`}
        />
        <Stat
          label="Зарлага"
          value={money(d.expenses.total)}
          sub={`Үлдэгдэл ${money(d.revenue.total - d.expenses.total)}`}
        />
        <Stat
          label="Тасалбар (төлсөн)"
          value={`${d.tickets_total.paid} / ${d.tickets_total.limit}`}
          sub={`${d.tickets_total.paid_people} хүн · Захиалсан ${d.tickets_total.reserved} · Орсон ${d.tickets_total.used_people} хүн · Хүлээгдэж буй захиалга ${d.orders_pending}`}
        />
        <Stat
          label="Тэмцээний бүртгэл"
          value={`${contestTotals.paid} / ${contestTotals.registered}`}
          sub="Төлсөн / нийт бүртгэл"
        />
      </div>

      {(attention > 0 || d.expenses.uncategorized > 0) && (
        <div className={`${a.section} ${a.grid}`}>
          {attention > 0 && (
            <Link href="/admin/finance">
              <Stat
                alert
                label="Анхаарах орлого"
                value={attention}
                sub={`Тохироогүй ${d.bank.unmatched} · Шалгах ${d.bank.review} → Санхүү хэсэгт ангилна уу`}
              />
            </Link>
          )}
          {d.bank.qpay_review > 0 && (
            <a href="/xmas2026/django-admin/payments/qpaytransaction/?needs_review__exact=1">
              <Stat alert label="Шалгах QPay төлбөр" value={d.bank.qpay_review} sub="Django admin → QPay гүйлгээ хэсэгт шийдвэрлэнэ үү →" />
            </a>
          )}
          {d.expenses.uncategorized > 0 && (
            <Link href="/admin/finance">
              <Stat alert label="Ангилаагүй зарлага" value={d.expenses.uncategorized} sub="Зориулалтыг нь нөхөж оруулна уу →" />
            </Link>
          )}
        </div>
      )}

      <div className={`${a.section} ${a.card}`}>
        <IncomeChart data={d.series} />
      </div>

      <div className={`${a.section} ${a.grid2}`}>
        <div className={a.card}>
          <h2 className={a.statLabel}>Тасалбарын борлуулалт</h2>
          <div className={a.list} style={{ marginTop: 14, gap: 16 }}>
            {d.tickets.length === 0 && <span className={a.muted}>Тасалбарын төрөл нэмээгүй байна.</span>}
            {d.tickets.map((t) => (
              <div key={t.id} className={a.meter}>
                <div className={a.meterRow}>
                  <strong>{t.name}</strong>
                  <span className={a.muted}>
                    Төлсөн {t.paid} · Захиалсан {t.reserved} / {t.limit}
                  </span>
                </div>
                <div className={a.meterTrack} title={`Төлсөн ${t.paid}, захиалсан ${t.reserved}, хязгаар ${t.limit}`}>
                  <span className={a.meterReserved} style={{ width: `${Math.min(100, (t.reserved / t.limit) * 100)}%` }} />
                  <span className={a.meterPaid} style={{ width: `${Math.min(100, (t.paid / t.limit) * 100)}%` }} />
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className={a.card}>
          <h2 className={a.statLabel}>Тэмцээнүүд</h2>
          <ul className={a.list} style={{ marginTop: 14, gap: 12 }}>
            {d.contests.map((c) => (
              <li key={c.id} className={a.meterRow}>
                <span>
                  <strong>{c.name}</strong>
                  <br />
                  <span className={a.muted}>
                    Хураамж {money(c.fee)}
                    {(c.has_registration || c.registered > 0) && ` · Төлсөн ${c.paid} · Хүлээгдэж буй ${c.pending}`}
                  </span>
                </span>
                <Badge
                  status={c.open ? "paid" : "cancelled"}
                  label={!c.has_registration ? "Зөвхөн удирдамж" : c.open ? "Бүртгэл нээлттэй" : "Хаалттай"}
                />
              </li>
            ))}
          </ul>
          <p className={a.muted} style={{ marginTop: 16, fontSize: "0.82rem" }}>
            Сүүлийн хуулга: {dateTime(d.bank.last_import)}
          </p>
        </div>
      </div>
    </>
  );
}
