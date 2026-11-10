"use client";

import { useState } from "react";
import { a, Empty, PageHead, Pager } from "@/components/admin/ui";
import { apiMessage, qs, useAdmin, type Page } from "@/components/admin/useAdmin";
import { useAuth } from "@/lib/auth";
import { dateTime, money } from "@/lib/format";

type Expense = {
  id: number;
  posted_at: string;
  amount: string;
  counterparty: string;
  description: string;
  category: string;
  category_label: string;
  purpose: string;
  note: string;
};
type Category = { value: string; label: string };
type Summary = { category: string; label: string; total: number; count: number };

export default function ExpensesAdminPage() {
  const { authFetch } = useAuth();
  const categories = useAdmin<Category[]>("/admin/expenses/categories/");
  const summary = useAdmin<Summary[]>("/admin/expenses/summary/");
  const [filters, setFilters] = useState({ category: "", q: "" });
  const [page, setPage] = useState(1);
  const list = useAdmin<Page<Expense>>(`/admin/expenses/${qs({ ...filters, page })}`);
  const [error, setError] = useState("");

  const setFilter = (k: keyof typeof filters, v: string) => {
    setFilters({ ...filters, [k]: v });
    setPage(1);
  };

  const exportCsv = async () => {
    setError("");
    try {
      const res = await authFetch(`/admin/expenses/export/${qs(filters)}`);
      const url = URL.createObjectURL(await res.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = "zarlaga.csv";
      link.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setError(apiMessage(e));
    }
  };

  const counted = (summary.data ?? []).filter((s) => s.category !== "excluded");
  const maxTotal = Math.max(1, ...counted.map((s) => s.total));

  return (
    <>
      <PageHead title="Зарлага" sub="Хуулгаас орсон зарлагын гүйлгээ. Ангилал, зориулалтыг нөхөж тайланд ашиглана.">
        <button type="button" className="btn btn-ghost" onClick={exportCsv}>
          CSV татах
        </button>
      </PageHead>
      {error && <p className={a.error}>{error}</p>}

      {counted.length > 0 && (
        <div className={a.card} style={{ marginBottom: 20 }}>
          <h2 className={a.statLabel} style={{ marginBottom: 12 }}>
            Ангиллаар (өдөрлөгт хамааралгүйг хассан) · Нийт {money(counted.reduce((s, c) => s + c.total, 0))}
          </h2>
          <div className={a.list} style={{ gap: 10 }}>
            {counted.map((s) => (
              <div key={s.category} className={a.meter}>
                <div className={a.meterRow}>
                  <span>
                    {s.label} <span className={a.muted}>({s.count})</span>
                  </span>
                  <strong>{money(s.total)}</strong>
                </div>
                <div className={a.meterTrack}>
                  <span className={a.meterPaid} style={{ width: `${(s.total / maxTotal) * 100}%` }} />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className={a.toolbar}>
        <input
          className={a.input}
          type="search"
          placeholder="Зориулалт, гүйлгээний утга..."
          value={filters.q}
          onChange={(e) => setFilter("q", e.target.value)}
        />
        <select className={a.select} value={filters.category} onChange={(e) => setFilter("category", e.target.value)}>
          <option value="">Бүх ангилал</option>
          {categories.data?.map((c) => (
            <option key={c.value} value={c.value}>
              {c.label}
            </option>
          ))}
        </select>
      </div>

      <div className={a.tableWrap}>
        <table className={a.table}>
          <thead>
            <tr>
              <th>Огноо</th>
              <th className={a.num}>Дүн</th>
              <th>Гүйлгээний утга</th>
              <th>Ангилал</th>
              <th style={{ minWidth: 240 }}>Зориулалт</th>
            </tr>
          </thead>
          <tbody>
            {list.data?.results.map((e) => (
              <ExpenseRow key={e.id} expense={e} categories={categories.data ?? []} onSaved={summary.reload} />
            ))}
          </tbody>
        </table>
        {list.data && list.data.results.length === 0 && <Empty>Зарлага алга.</Empty>}
      </div>
      {list.data && <Pager page={page} count={list.data.count} onPage={setPage} />}
    </>
  );
}

function ExpenseRow({ expense, categories, onSaved }: { expense: Expense; categories: Category[]; onSaved: () => void }) {
  const { authApi } = useAuth();
  const [category, setCategory] = useState(expense.category);
  const [purpose, setPurpose] = useState(expense.purpose);
  const [saved, setSaved] = useState(expense.purpose);
  const [state, setState] = useState<"" | "saving" | "ok" | "error">("");

  const save = async (patch: Partial<Pick<Expense, "category" | "purpose">>) => {
    setState("saving");
    try {
      await authApi(`/admin/expenses/${expense.id}/`, { method: "PATCH", body: JSON.stringify(patch) });
      if (patch.purpose !== undefined) setSaved(patch.purpose);
      setState("ok");
      onSaved();
    } catch {
      setState("error");
    }
  };

  return (
    <tr>
      <td className={a.nowrap}>{dateTime(expense.posted_at)}</td>
      <td className={a.num}>{money(expense.amount)}</td>
      <td>
        {expense.description || "—"}
        <div className={a.muted} style={{ fontSize: "0.8rem" }}>
          {expense.counterparty}
        </div>
      </td>
      <td>
        <select
          className={a.select}
          value={category}
          onChange={(e) => {
            setCategory(e.target.value);
            void save({ category: e.target.value });
          }}
        >
          {categories.map((c) => (
            <option key={c.value} value={c.value}>
              {c.label}
            </option>
          ))}
        </select>
      </td>
      <td>
        <input
          className={a.input}
          style={{ width: "100%" }}
          value={purpose}
          placeholder="Юунд зарцуулсан бэ?"
          onChange={(e) => setPurpose(e.target.value)}
          onBlur={() => purpose !== saved && save({ purpose })}
          onKeyDown={(e) => e.key === "Enter" && (e.target as HTMLInputElement).blur()}
        />
        {state === "saving" && <small className={a.muted}>Хадгалж байна...</small>}
        {state === "ok" && <small className={a.ok}>Хадгалагдлаа</small>}
        {state === "error" && <small className={a.error}>Хадгалж чадсангүй</small>}
      </td>
    </tr>
  );
}
