"use client";

import { useRef, useState, type FormEvent } from "react";
import { a, Badge, Empty, PageHead, Pager, Stat } from "@/components/admin/ui";
import { apiMessage, qs, useAdmin, type Page } from "@/components/admin/useAdmin";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateOnly, dateTime, money } from "@/lib/format";

type Statement = {
  id: number;
  file_name: string;
  period_start: string;
  period_end: string;
  total_credit: string;
  total_debit: string;
  rows_new: number;
  rows_duplicate: number;
  warnings: string;
  imported_by: string;
  imported_at: string;
};

type ImportResult = {
  new: number;
  duplicates: number;
  matched: number;
  review: number;
  unmatched: number;
  expenses: number;
  warnings: string[];
};

type Txn = {
  id: number;
  posted_at: string;
  direction: "in" | "out";
  amount: string;
  counterparty: string;
  description: string;
  status: string;
  status_label: string;
  review_note: string;
  suggested_code: string;
  income_category: string;
  income_category_label: string;
  payment: { kind: string; kind_label: string; code: string; label: string } | null;
  expense: { id: number; category: string; category_label: string; purpose: string } | null;
};

type Line = { key: string; label: string; total: number; count: number };
type Finance = {
  income: Line[];
  income_total: number;
  unclassified: { total: number; count: number };
  excluded: { total: number; count: number };
  expense: Line[];
  expense_total: number;
  expense_uncategorized: number;
  net: number;
  groups: { auto: number; rest: number };
};
type Option = { value: string; label: string };

type Filters = { group: "rest" | "auto" | ""; direction: "" | "in" | "out"; kind: string; category: string; q: string };
const INITIAL: Filters = { group: "rest", direction: "", kind: "", category: "", q: "" };

export default function FinancePage() {
  const { authFetch } = useAuth();
  const finance = useAdmin<Finance>("/admin/finance/");
  const statements = useAdmin<Page<Statement>>("/admin/statements/");
  const incomeCats = useAdmin<Option[]>("/admin/transactions/income-categories/");
  const expenseCats = useAdmin<Option[]>("/admin/expenses/categories/");
  const [filters, setFilters] = useState<Filters>(INITIAL);
  const [page, setPage] = useState(1);
  const list = useAdmin<Page<Txn>>(`/admin/transactions/${qs({ ...filters, page })}`);
  const [error, setError] = useState("");

  const setFilter = (patch: Partial<Filters>) => {
    setFilters((f) => ({ ...f, ...patch }));
    setPage(1);
  };
  const refresh = () => {
    list.reload();
    finance.reload();
  };

  const exportCsv = async () => {
    setError("");
    try {
      const res = await authFetch("/admin/expenses/export/");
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

  const f = finance.data;
  const pick = (direction: "in" | "out", key: string) => {
    const active = direction === "in" ? filters.direction === "in" && filters.kind === key : filters.direction === "out" && filters.category === key;
    setFilter(
      active
        ? { group: "", direction, kind: "", category: "" }
        : { group: "", direction, kind: direction === "in" ? key : "", category: direction === "out" ? key : "" },
    );
  };

  return (
    <>
      <PageHead title="Санхүү" sub="Хуулга оруулахад гүйлгээний утгаас төлбөрийн кодыг хайж тасалбар, тэмцээний бүртгэлийг автоматаар баталгаажуулна.">
        <button type="button" className="btn btn-ghost" onClick={exportCsv}>
          Зарлага CSV татах
        </button>
      </PageHead>
      {error && <p className={a.error}>{error}</p>}

      <Upload
        onImported={() => {
          statements.reload();
          setFilters(INITIAL);
          setPage(1);
          refresh();
        }}
      />

      {f && (
        <>
          <div className={`${a.section} ${a.grid}`}>
            <Stat label="Нийт орлого" value={money(f.income_total)} sub="Тасалбар, тэмцээн, бусад ангилсан орлого" />
            <Stat label="Нийт зарлага" value={money(f.expense_total)} sub="«Өдөрлөгт хамааралгүй»-г тооцохгүй" />
            <Stat label="Цэвэр дүн" value={money(f.net)} sub="Орлого − зарлага" />
            <Stat
              alert={f.unclassified.count + f.expense_uncategorized > 0}
              label="Ангилах шаардлагатай"
              value={f.unclassified.count + f.expense_uncategorized}
              sub={`Орлого ${f.unclassified.count} · Зарлага ${f.expense_uncategorized}`}
            />
          </div>

          <div className={`${a.section} ${a.grid2}`}>
            <div className={a.card}>
              <h2 className={a.statLabel}>Орлого — юуны орлого вэ</h2>
              <div className={a.breakdown}>
                {f.income.map((i) => (
                  <button
                    key={i.key}
                    type="button"
                    aria-pressed={filters.direction === "in" && filters.kind === i.key}
                    disabled={i.count === 0}
                    onClick={() => pick("in", i.key)}
                  >
                    <span>
                      {i.label} <span className={a.muted}>({i.count})</span>
                    </span>
                    <strong>{money(i.total)}</strong>
                  </button>
                ))}
                <button
                  type="button"
                  aria-pressed={filters.direction === "in" && filters.kind === "unclassified"}
                  disabled={f.unclassified.count === 0}
                  onClick={() => pick("in", "unclassified")}
                >
                  <span>
                    Ангилаагүй орлого <span className={a.muted}>({f.unclassified.count})</span>
                  </span>
                  <strong>{money(f.unclassified.total)}</strong>
                </button>
                <button
                  type="button"
                  aria-pressed={filters.direction === "in" && filters.kind === "excluded"}
                  disabled={f.excluded.count === 0}
                  onClick={() => pick("in", "excluded")}
                >
                  <span>
                    Хамааралгүй <span className={a.muted}>({f.excluded.count})</span>
                  </span>
                  <strong className={a.muted}>{money(f.excluded.total)}</strong>
                </button>
              </div>
            </div>
            <div className={a.card}>
              <h2 className={a.statLabel}>Зарлага — ангиллаар</h2>
              <div className={a.breakdown}>
                {f.expense.length === 0 && <span className={a.muted}>Зарлага алга.</span>}
                {f.expense.map((e) => (
                  <button
                    key={e.key}
                    type="button"
                    aria-pressed={filters.direction === "out" && filters.category === e.key}
                    onClick={() => pick("out", e.key)}
                  >
                    <span>
                      {e.label} <span className={a.muted}>({e.count})</span>
                    </span>
                    <strong>{money(e.total)}</strong>
                  </button>
                ))}
              </div>
            </div>
          </div>
        </>
      )}

      <section className={a.section}>
        <h2>Гүйлгээнүүд</h2>
        <div className={a.tabs}>
          <button type="button" aria-pressed={filters.group === "rest"} onClick={() => setFilter({ ...INITIAL, q: filters.q })}>
            Бусад гүйлгээ{f ? ` (${f.groups.rest})` : ""}
          </button>
          <button type="button" aria-pressed={filters.group === "auto"} onClick={() => setFilter({ ...INITIAL, group: "auto", q: filters.q })}>
            Автоматаар бүртгэгдсэн{f ? ` (${f.groups.auto})` : ""}
          </button>
          <button
            type="button"
            aria-pressed={filters.group === "" && !filters.direction}
            onClick={() => setFilter({ ...INITIAL, group: "", q: filters.q })}
          >
            Бүх гүйлгээ
          </button>
        </div>
        <div className={a.toolbar}>
          <input
            className={a.input}
            type="search"
            placeholder="Гүйлгээний утга, данс..."
            value={filters.q}
            onChange={(e) => setFilter({ q: e.target.value })}
          />
          <select
            className={a.select}
            value={filters.direction}
            onChange={(e) => setFilter({ direction: e.target.value as Filters["direction"], kind: "", category: "" })}
          >
            <option value="">Орлого, зарлага</option>
            <option value="in">Орлого</option>
            <option value="out">Зарлага</option>
          </select>
          {filters.direction === "in" && (
            <select className={a.select} value={filters.kind} onChange={(e) => setFilter({ kind: e.target.value })}>
              <option value="">Бүх орлого</option>
              <option value="ticket">Тасалбар</option>
              <option value="contest">Тэмцээний бүртгэл</option>
              {incomeCats.data?.map((c) => (
                <option key={c.value} value={c.value}>
                  {c.label}
                </option>
              ))}
              <option value="unclassified">Ангилаагүй</option>
              <option value="excluded">Хамааралгүй</option>
            </select>
          )}
          {filters.direction === "out" && (
            <select className={a.select} value={filters.category} onChange={(e) => setFilter({ category: e.target.value })}>
              <option value="">Бүх ангилал</option>
              {expenseCats.data?.map((c) => (
                <option key={c.value} value={c.value}>
                  {c.label}
                </option>
              ))}
            </select>
          )}
        </div>
        <p className={a.muted} style={{ marginBottom: 10, fontSize: "0.85rem" }}>
          {filters.group === "rest"
            ? "Кодоор автоматаар таараагүй бүх гүйлгээ. Орлогыг ангилах эсвэл кодоор нь тасалбар/тэмцээнд холбох, зарлагын ангиллыг сонгоно."
            : filters.group === "auto"
              ? "Гүйлгээний утган дахь кодоор тасалбарын захиалга, тэмцээний бүртгэлд автоматаар холбогдсон гүйлгээ."
              : "Шүүлтүүрээр сонгосон гүйлгээ."}
        </p>
        <div className={a.tableWrap}>
          <table className={a.table}>
            <thead>
              <tr>
                <th>Огноо</th>
                <th className={a.num}>Дүн</th>
                <th>Гүйлгээний утга</th>
                <th>Ангилал</th>
              </tr>
            </thead>
            <tbody>
              {list.data?.results.map((t) => (
                <TxnRow key={t.id} txn={t} incomeCats={incomeCats.data ?? []} expenseCats={expenseCats.data ?? []} onChange={refresh} />
              ))}
            </tbody>
          </table>
          {list.data && list.data.results.length === 0 && <Empty>Гүйлгээ алга.</Empty>}
        </div>
        {list.data && <Pager page={page} count={list.data.count} onPage={setPage} />}
      </section>

      <details className={a.section}>
        <summary className={a.statLabel} style={{ cursor: "pointer" }}>
          Оруулсан хуулгууд ({statements.data?.count ?? 0})
        </summary>
        <div className={a.tableWrap} style={{ marginTop: 12 }}>
          <table className={a.table}>
            <thead>
              <tr>
                <th>Огноо</th>
                <th>Файл</th>
                <th>Хамрах хугацаа</th>
                <th className={a.num}>Орлого</th>
                <th className={a.num}>Зарлага</th>
                <th className={a.num}>Шинэ / Давхардсан</th>
                <th>Оруулсан</th>
              </tr>
            </thead>
            <tbody>
              {statements.data?.results.map((s) => (
                <tr key={s.id}>
                  <td className={a.nowrap}>{dateTime(s.imported_at)}</td>
                  <td>
                    {s.file_name}
                    {s.warnings && <div className={a.error}>{s.warnings}</div>}
                  </td>
                  <td className={a.nowrap}>
                    {dateOnly(s.period_start)} – {dateOnly(s.period_end)}
                  </td>
                  <td className={a.num}>{money(s.total_credit)}</td>
                  <td className={a.num}>{money(s.total_debit)}</td>
                  <td className={a.num}>
                    {s.rows_new} / {s.rows_duplicate}
                  </td>
                  <td>{s.imported_by}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {statements.data?.results.length === 0 && <Empty>Хуулга оруулаагүй байна.</Empty>}
        </div>
      </details>
    </>
  );
}

function Upload({ onImported }: { onImported: () => void }) {
  const { authApi } = useAuth();
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<ImportResult | null>(null);
  const [errors, setErrors] = useState<string[]>([]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const file = input.current?.files?.[0];
    if (!file) return;
    setBusy(true);
    setResult(null);
    setErrors([]);
    const body = new FormData();
    body.append("file", file);
    try {
      setResult(await authApi<ImportResult>("/admin/statements/", { method: "POST", body }));
      if (input.current) input.current.value = "";
      onImported();
    } catch (err) {
      const fileErr = err instanceof ApiError ? err.errors.file : null;
      setErrors(Array.isArray(fileErr) ? (fileErr as string[]) : [apiMessage(err)]);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className={a.card} onSubmit={submit}>
      <div className={a.toolbar} style={{ marginBottom: 0 }}>
        <strong>Хуулга оруулах</strong>
        <input ref={input} className={a.input} type="file" accept=".xlsx" required />
        <button type="submit" className="btn btn-primary" disabled={busy}>
          {busy ? "Шалгаж байна..." : "Оруулах"}
        </button>
      </div>
      <p className={a.muted} style={{ marginTop: 8, fontSize: "0.82rem" }}>
        Худалдаа хөгжлийн банк эсвэл Хаан банкны дансны хуулга (.xlsx). Үлдэгдэл, нийт дүн, дансны дугаарыг шалгаж, алдаатай бол бүхэлд нь
        буцаана. Өмнө орсон гүйлгээ давхардахгүй.
      </p>
      {result && (
        <div className={a.ok} style={{ marginTop: 10 }}>
          Шинэ {result.new} гүйлгээ (давхардсан {result.duplicates} алгассан) · Автоматаар бүртгэгдсэн {result.matched} · Шалгах{" "}
          {result.review} · Ангилаагүй орлого {result.unmatched} · Зарлага {result.expenses}
          {result.warnings.map((w) => (
            <div key={w} className={a.error}>
              {w}
            </div>
          ))}
        </div>
      )}
      {errors.length > 0 && (
        <ul className={`${a.list} ${a.error}`} style={{ marginTop: 10 }}>
          {errors.map((er) => (
            <li key={er}>{er}</li>
          ))}
        </ul>
      )}
    </form>
  );
}

function TxnRow({
  txn,
  incomeCats,
  expenseCats,
  onChange,
}: {
  txn: Txn;
  incomeCats: Option[];
  expenseCats: Option[];
  onChange: () => void;
}) {
  const { authApi } = useAuth();
  // Утасны дугаараар таарсан бүртгэлийн кодыг урьдчилан бөглөнө — админ холбогдож тодруулаад «Холбох» дарна.
  const [code, setCode] = useState(txn.suggested_code ?? "");
  const [purpose, setPurpose] = useState(txn.expense?.purpose ?? "");
  const [error, setError] = useState("");
  const unlinkedIncome = txn.direction === "in" && !txn.payment;
  const unclassified = unlinkedIncome && (txn.status === "unmatched" || txn.status === "review");
  const incomeValue = txn.status === "ignored" ? "excluded" : txn.income_category;

  const run = async (path: string, init: RequestInit) => {
    setError("");
    try {
      await authApi(path, init);
      onChange();
    } catch (e) {
      setError(apiMessage(e).replace(/^(code|category): /, ""));
    }
  };
  const post = (action: string, body: object) =>
    run(`/admin/transactions/${txn.id}/${action}/`, { method: "POST", body: JSON.stringify(body) });
  const patchExpense = (body: object) =>
    txn.expense && run(`/admin/expenses/${txn.expense.id}/`, { method: "PATCH", body: JSON.stringify(body) });

  return (
    <tr>
      <td className={a.nowrap}>{dateTime(txn.posted_at)}</td>
      <td className={a.num}>
        <strong className={txn.direction === "in" ? a.good : undefined}>
          {txn.direction === "in" ? "+" : "−"}
          {money(txn.amount)}
        </strong>
      </td>
      <td>
        {txn.description || "—"}
        <div className={a.muted} style={{ fontSize: "0.8rem" }}>
          {txn.counterparty}
        </div>
      </td>
      <td style={{ minWidth: 260 }}>
        {txn.payment && (
          <span>
            <Badge status="paid" label={txn.payment.kind_label} /> <span className={a.mono}>{txn.payment.code}</span>
            <div className={a.muted} style={{ fontSize: "0.8rem" }}>
              {txn.payment.label}
            </div>
          </span>
        )}

        {unlinkedIncome && (
          <>
            <select
              className={a.select}
              value={incomeValue}
              onChange={(e) => post("categorize", { category: e.target.value })}
              aria-label="Орлогын ангилал"
            >
              <option value="">— Ангилаагүй —</option>
              {incomeCats.map((c) => (
                <option key={c.value} value={c.value}>
                  {c.label}
                </option>
              ))}
              <option value="excluded">Хамааралгүй</option>
            </select>
            {unclassified && (
              <form
                className={a.actions}
                style={{ marginTop: 6 }}
                onSubmit={(e) => {
                  e.preventDefault();
                  void post("match", { code });
                }}
              >
                <input
                  className={`${a.input} ${a.mono}`}
                  placeholder="Тасалбар / тэмцээний код"
                  value={code}
                  onChange={(e) => setCode(e.target.value.toUpperCase())}
                  style={{ width: 170, minHeight: 34 }}
                />
                <button type="submit" className={`btn btn-primary ${a.small}`} disabled={!code}>
                  {txn.suggested_code && code === txn.suggested_code ? "Санал болгосонтой холбох" : "Холбох"}
                </button>
              </form>
            )}
            {txn.review_note && (
              <div className={a.muted} style={{ fontSize: "0.8rem", marginTop: 4 }}>
                {txn.review_note}
              </div>
            )}
          </>
        )}

        {txn.expense && (
          <>
            <select
              className={a.select}
              value={txn.expense.category}
              onChange={(e) => patchExpense({ category: e.target.value })}
              aria-label="Зарлагын ангилал"
            >
              {expenseCats.map((c) => (
                <option key={c.value} value={c.value}>
                  {c.label}
                </option>
              ))}
            </select>
            <input
              className={a.input}
              style={{ marginTop: 6, minHeight: 34 }}
              placeholder="Зориулалт"
              value={purpose}
              onChange={(e) => setPurpose(e.target.value)}
              onBlur={() => purpose !== (txn.expense?.purpose ?? "") && patchExpense({ purpose })}
            />
          </>
        )}
        {error && <div className={a.error}>{error}</div>}
      </td>
    </tr>
  );
}
