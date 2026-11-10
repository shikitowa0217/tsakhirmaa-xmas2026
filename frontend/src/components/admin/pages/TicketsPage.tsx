"use client";

import { Fragment, useState, type FormEvent } from "react";
import { a, Badge, Empty, PageHead, Pager } from "@/components/admin/ui";
import { apiMessage, qs, useAdmin, type Page } from "@/components/admin/useAdmin";
import { ApiError, errorText } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateTime, fromLocalInput, money, toLocalInput } from "@/lib/format";

type TicketType = {
  id: number;
  name: string;
  description: string;
  price: number;
  sales_limit: number;
  sales_end: string;
  max_per_order: number;
  is_active: boolean;
  reserved: number;
  paid: number;
  used: number;
};

type Order = {
  id: number;
  payment_code: string;
  ticket_type_name: string;
  quantity: number;
  amount_due: number;
  paid_amount: number;
  phone: string;
  email: string;
  user_email: string;
  status: string;
  status_label: string;
  created_at: string;
  expires_at: string;
  paid_at: string | null;
  ticket: {
    number: string;
    quantity: number;
    status: string;
    status_label: string;
    used_at: string | null;
    email_sent_at: string | null;
  } | null;
  payments: { amount: number; posted_at: string; method: string; description: string }[];
};

export default function TicketsAdminPage() {
  const types = useAdmin<TicketType[]>("/admin/ticket-types/");
  const [editing, setEditing] = useState<TicketType | "new" | null>(null);

  return (
    <>
      <PageHead title="Тасалбар" sub="Тасалбарын төрөл, захиалга болон үүдний шалгалт">
        <button type="button" className="btn btn-primary" onClick={() => setEditing("new")}>
          + Тасалбарын төрөл
        </button>
      </PageHead>

      <CheckIn />

      {editing && (
        <TypeForm
          initial={editing === "new" ? null : editing}
          onDone={() => {
            setEditing(null);
            types.reload();
          }}
          onCancel={() => setEditing(null)}
        />
      )}

      <section className={a.section}>
        <h2>Тасалбарын төрлүүд</h2>
        <div className={a.tableWrap}>
          <table className={a.table}>
            <thead>
              <tr>
                <th>Нэр</th>
                <th className={a.num}>Үнэ</th>
                <th className={a.num}>Төлсөн</th>
                <th className={a.num}>Захиалсан / Хязгаар</th>
                <th className={a.num}>Орсон</th>
                <th>Борлуулах сүүлийн өдөр</th>
                <th>Төлөв</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {types.data?.map((t) => (
                <tr key={t.id}>
                  <td>
                    <strong>{t.name}</strong>
                    {t.description && <div className={a.muted}>{t.description}</div>}
                  </td>
                  <td className={a.num}>{money(t.price)}</td>
                  <td className={a.num}>{t.paid}</td>
                  <td className={a.num}>
                    {t.reserved} / {t.sales_limit}
                  </td>
                  <td className={a.num}>{t.used}</td>
                  <td className={a.nowrap}>{dateTime(t.sales_end)}</td>
                  <td>
                    <Badge status={t.is_active ? "paid" : "cancelled"} label={t.is_active ? "Идэвхтэй" : "Идэвхгүй"} />
                  </td>
                  <td>
                    <button type="button" className={`btn btn-ghost ${a.small}`} onClick={() => setEditing(t)}>
                      Засах
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {types.data?.length === 0 && <Empty>Тасалбарын төрөл нэмээгүй байна.</Empty>}
        </div>
      </section>

      <Orders types={types.data ?? []} />
    </>
  );
}

function TypeForm({ initial, onDone, onCancel }: { initial: TicketType | null; onDone: () => void; onCancel: () => void }) {
  const { authApi } = useAuth();
  const [form, setForm] = useState({
    name: initial?.name ?? "",
    description: initial?.description ?? "",
    price: String(initial?.price ?? ""),
    sales_limit: String(initial?.sales_limit ?? ""),
    sales_end: toLocalInput(initial?.sales_end) || "2026-12-19T12:00",
    max_per_order: String(initial?.max_per_order ?? 10),
    is_active: initial?.is_active ?? true,
  });
  const [error, setError] = useState("");
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setForm({ ...form, [k]: e.target.value });

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    const body = {
      ...form,
      price: Number(form.price),
      sales_limit: Number(form.sales_limit),
      max_per_order: Number(form.max_per_order),
      sales_end: fromLocalInput(form.sales_end),
    };
    try {
      await authApi(initial ? `/admin/ticket-types/${initial.id}/` : "/admin/ticket-types/", {
        method: initial ? "PATCH" : "POST",
        body: JSON.stringify(body),
      });
      onDone();
    } catch (err) {
      setError(apiMessage(err));
    }
  };

  return (
    <form className={`${a.card} ${a.section}`} onSubmit={submit}>
      <h2 className={a.statLabel} style={{ marginBottom: 12 }}>
        {initial ? `«${initial.name}» засах` : "Шинэ тасалбарын төрөл"}
      </h2>
      <div className={a.form}>
        <label>
          Тасалбарын нэр
          <input className={a.input} value={form.name} onChange={set("name")} required />
        </label>
        <label>
          Үнэ (₮)
          <input className={a.input} type="number" min={0} value={form.price} onChange={set("price")} required />
        </label>
        <label>
          Борлуулах хязгаар
          <input className={a.input} type="number" min={1} value={form.sales_limit} onChange={set("sales_limit")} required />
        </label>
        <label>
          Борлуулах сүүлийн өдөр
          <input className={a.input} type="datetime-local" value={form.sales_end} onChange={set("sales_end")} required />
        </label>
        <label>
          Нэг захиалгад дээд тал нь
          <input className={a.input} type="number" min={1} value={form.max_per_order} onChange={set("max_per_order")} />
        </label>
        <label className={a.check}>
          <input type="checkbox" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />
          Идэвхтэй
        </label>
        <label className={a.wide}>
          Тайлбар
          <input className={a.input} value={form.description} onChange={set("description")} />
        </label>
        <div className={`${a.actions} ${a.wide}`}>
          <button type="submit" className="btn btn-primary">
            Хадгалах
          </button>
          <button type="button" className="btn btn-ghost" onClick={onCancel}>
            Болих
          </button>
          {error && <span className={a.error}>{error}</span>}
        </div>
      </div>
    </form>
  );
}

function CheckIn() {
  const { authApi } = useAuth();
  const [code, setCode] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      const t = await authApi<{ number: string; ticket_type: string; quantity: number }>("/tickets/check-in/", {
        method: "POST",
        body: JSON.stringify({ code }),
      });
      setMsg({ ok: true, text: `✓ ${t.number} — ${t.ticket_type}. ${t.quantity} хүн нэвтрүүлнэ.` });
      setCode("");
    } catch (err) {
      // 409: ашиглагдсан, 404: олдсонгүй/хуурамч QR — серверийн мессежийг харуулна.
      const detail = err instanceof ApiError ? errorText(err.errors.detail) : undefined;
      setMsg({ ok: false, text: detail ?? apiMessage(err) });
    }
  };

  return (
    <form className={a.card} onSubmit={submit}>
      <div className={a.toolbar} style={{ marginBottom: 0 }}>
        <strong>Үүдний шалгалт</strong>
        <input
          className={`${a.input} ${a.mono}`}
          placeholder="8 оронтой дугаар эсвэл QR"
          value={code}
          onChange={(e) => setCode(e.target.value.toUpperCase())}
          style={{ flex: "1 1 200px", maxWidth: 280 }}
        />
        <button type="submit" className="btn btn-primary" disabled={!code}>
          Шалгах
        </button>
        {msg && <span className={msg.ok ? a.ok : a.error}>{msg.text}</span>}
      </div>
    </form>
  );
}

function Orders({ types }: { types: TicketType[] }) {
  const { authApi } = useAuth();
  const [filters, setFilters] = useState({ status: "", ticket_type: "", q: "" });
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState<number | null>(null);
  const [error, setError] = useState("");
  const list = useAdmin<Page<Order>>(`/admin/orders/${qs({ ...filters, page })}`);

  const setFilter = (k: keyof typeof filters, v: string) => {
    setFilters({ ...filters, [k]: v });
    setPage(1);
  };

  const act = async (o: Order, action: "cancel" | "reactivate" | "resend-email") => {
    if (action === "cancel" && !confirm(`${o.payment_code} захиалгыг цуцлах уу?`)) return;
    setError("");
    try {
      await authApi(`/admin/orders/${o.id}/${action}/`, { method: "POST" });
      list.reload();
    } catch (e) {
      setError(apiMessage(e));
    }
  };

  return (
    <section className={a.section}>
      <h2>Захиалгууд</h2>
      <div className={a.toolbar}>
        <input
          className={a.input}
          type="search"
          placeholder="6 оронтой код, тасалбарын дугаар, утас, имэйл..."
          value={filters.q}
          onChange={(e) => setFilter("q", e.target.value)}
        />
        <select className={a.select} value={filters.ticket_type} onChange={(e) => setFilter("ticket_type", e.target.value)}>
          <option value="">Бүх төрөл</option>
          {types.map((t) => (
            <option key={t.id} value={t.id}>
              {t.name}
            </option>
          ))}
        </select>
        <select className={a.select} value={filters.status} onChange={(e) => setFilter("status", e.target.value)}>
          <option value="">Бүх төлөв</option>
          <option value="pending">Төлбөр баталгаажаагүй</option>
          <option value="paid">Төлбөр баталгаажсан</option>
          <option value="cancelled">Цуцлагдсан</option>
        </select>
      </div>
      {error && <p className={a.error}>{error}</p>}
      <div className={a.tableWrap}>
        <table className={a.table}>
          <thead>
            <tr>
              <th>Код</th>
              <th>Төрөл</th>
              <th className={a.num}>Тоо</th>
              <th className={a.num}>Төлсөн / Дүн</th>
              <th>Холбоо барих</th>
              <th>Төлөв</th>
              <th>Огноо</th>
            </tr>
          </thead>
          <tbody>
            {list.data?.results.map((o) => (
              <Fragment key={o.id}>
                <tr className={`${a.clickable} ${open === o.id ? a.expanded : ""}`} onClick={() => setOpen(open === o.id ? null : o.id)}>
                  <td className={a.mono}>{o.payment_code}</td>
                  <td>{o.ticket_type_name}</td>
                  <td className={a.num}>{o.quantity}</td>
                  <td className={a.num}>
                    {money(o.paid_amount)} / {money(o.amount_due)}
                  </td>
                  <td>
                    {o.phone}
                    <br />
                    <span className={a.muted}>{o.email}</span>
                  </td>
                  <td>
                    <Badge status={o.status} label={o.status_label} />
                  </td>
                  <td className={a.nowrap}>{dateTime(o.created_at)}</td>
                </tr>
                {open === o.id && (
                  <tr className={a.expanded}>
                    <td colSpan={7}>
                      <div className={a.detail}>
                        <div>
                          <h3>Тасалбар</h3>
                          {o.ticket ? (
                            <>
                              <p>
                                <span className={a.mono} style={{ fontSize: "1.2rem", letterSpacing: "0.12em" }}>
                                  {o.ticket.number}
                                </span>{" "}
                                · {o.ticket.quantity} хүн <Badge status={o.ticket.status === "active" ? "paid" : o.ticket.status} label={o.ticket.status_label} />
                              </p>
                              <p className={a.muted} style={{ fontSize: "0.85rem", marginTop: 6 }}>
                                {o.ticket.used_at ? `Үүдэнд нэвтэрсэн: ${dateTime(o.ticket.used_at)}` : "Үүдэнд нэвтрээгүй"}
                                <br />
                                {o.ticket.email_sent_at
                                  ? `QR имэйл илгээсэн: ${dateTime(o.ticket.email_sent_at)}`
                                  : "QR имэйл илгээгдээгүй"}
                              </p>
                            </>
                          ) : (
                            <p className={a.muted}>
                              Төлбөр баталгаажмагц тасалбар (8 оронтой дугаар, QR) үүснэ. Төлөх хугацаа:{" "}
                              {dateTime(o.expires_at)} — дараа нь захиалга устна.
                            </p>
                          )}
                        </div>
                        <div>
                          <h3>Төлбөр</h3>
                          {o.payments.length === 0 ? (
                            <p className={a.muted}>Төлбөр ороогүй. Төлөх хугацаа: {dateTime(o.expires_at)}</p>
                          ) : (
                            <ul className={a.list}>
                              {o.payments.map((p, i) => (
                                <li key={i}>
                                  {dateTime(p.posted_at)} · <strong>{money(p.amount)}</strong> · {p.method}
                                </li>
                              ))}
                            </ul>
                          )}
                          <p className={a.muted} style={{ marginTop: 10, fontSize: "0.82rem" }}>
                            Хэрэглэгч: {o.user_email || "Бүртгэлгүй"}
                          </p>
                        </div>
                        <div>
                          <h3>Үйлдэл</h3>
                          <div className={a.actions}>
                            {o.status === "pending" && (
                              <button type="button" className={`btn btn-ghost ${a.small}`} onClick={() => act(o, "cancel")}>
                                Цуцлах
                              </button>
                            )}
                            {o.status === "cancelled" && (
                              <button type="button" className={`btn btn-ghost ${a.small}`} onClick={() => act(o, "reactivate")}>
                                Сэргээх
                              </button>
                            )}
                            {o.status === "paid" && (
                              <button type="button" className={`btn btn-ghost ${a.small}`} onClick={() => act(o, "resend-email")}>
                                QR имэйл дахин илгээх
                              </button>
                            )}
                          </div>
                        </div>
                      </div>
                    </td>
                  </tr>
                )}
              </Fragment>
            ))}
          </tbody>
        </table>
        {list.data && list.data.results.length === 0 && <Empty>Захиалга алга.</Empty>}
      </div>
      {list.data && <Pager page={page} count={list.data.count} onPage={setPage} />}
    </section>
  );
}
