"use client";

import { useRef, useState, type FormEvent } from "react";
import { a, Badge, Empty, PageHead, Pager, Stat } from "@/components/admin/ui";
import { apiMessage, qs, useAdmin, type Page } from "@/components/admin/useAdmin";
import { useConfirm } from "@/components/ui/useConfirm";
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
  /** Дансанд орохоос өмнө суутгасан QPay шимтгэл */
  withheld_fee: string;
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
  refund: { id: number; code: string; label: string; reason: string; kind_label: string } | null;
};

type RefundRow = {
  id: number;
  kind_label: string;
  code: string;
  label: string;
  amount: string;
  reason: string;
  created_by: string;
  created_at: string;
  transaction: number | null;
};

type RefundPreview = {
  code: string;
  status: string;
  paid_amount: number;
  amount_due: number;
  /** Урьдчилан бүртгэсэн ижил дүнтэй буцаалттай нийлнэ (шинэ буцаалт үүсэхгүй) */
  links_pending: boolean;
  /** Тасалбарын захиалга цуцлагдаж QR хүчингүй болно */
  will_cancel: boolean;
  /** Төлөгдсөн тэмцээний бүртгэл «Төлбөр хүлээгдэж байна» болно (бүртгэл цуцлагдахгүй) */
  will_unpay: boolean;
};

const refundOutcome = (p: RefundPreview) =>
  p.links_pending
    ? "Урьдчилан бүртгэсэн ижил дүнтэй буцаалттай нийлнэ — дахин хасагдахгүй, төлөв өөрчлөгдөхгүй."
    : p.will_cancel
      ? "Буцаалтын дараа тасалбарын захиалга ЦУЦЛАГДАНА (QR хүчингүй болж, тоо нь чөлөөлөгдөнө)."
      : p.will_unpay
        ? "Бүртгэл «Төлбөр хүлээгдэж байна» болно. Бүртгэл цуцлагдахгүй — цуцлах бол бүртгэлийн хуудаснаас тусад нь цуцална."
        : "Төлөв өөрчлөгдөхгүй (илүү төлөлтийг буцааж байна, эсвэл аль хэдийн цуцлагдсан).";

type Line = { key: string; label: string; total: number; count: number; gross?: number; refunded?: number };
type Finance = {
  income: Line[];
  income_total: number;
  unclassified: { total: number; count: number };
  excluded: { total: number; count: number };
  /** Хуулгын QPay мөрүүд — орлогод аль хэдийн тооцсон тул нийт орлогод ордоггүй */
  qpay_deposits: { total: number; count: number };
  expense: Line[];
  expense_total: number;
  expense_uncategorized: number;
  refunds: { total: number; count: number; pending: { total: number; count: number } };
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
            <Stat label="Нийт зарлага" value={money(f.expense_total)} sub="«Өдөрлөгт хамааралгүй», буцаалтыг тооцохгүй" />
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
                      {!!i.refunded && (
                        <span className={a.muted} style={{ display: "block", fontSize: "0.8rem" }}>
                          {money(i.gross ?? 0)} − буцаалт {money(i.refunded)}
                        </span>
                      )}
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
                  aria-pressed={filters.direction === "in" && filters.kind === "qpay"}
                  disabled={f.qpay_deposits.count === 0}
                  onClick={() => pick("in", "qpay")}
                >
                  <span>
                    QPay тасалбар <span className={a.muted}>({f.qpay_deposits.count})</span>
                    <span className={a.muted} style={{ display: "block", fontSize: "0.8rem" }}>
                      Орсон дүн + шимтгэл. Дээрх орлогод аль хэдийн тооцсон.
                    </span>
                  </span>
                  <strong className={a.muted}>{money(f.qpay_deposits.total)}</strong>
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
                <button
                  type="button"
                  aria-pressed={filters.direction === "out" && filters.category === "refund"}
                  disabled={f.refunds.count === 0}
                  onClick={() => pick("out", "refund")}
                >
                  <span>
                    Буцаалт (орлогоос хассан) <span className={a.muted}>({f.refunds.count})</span>
                  </span>
                  <strong className={a.muted}>−{money(f.refunds.total)}</strong>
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

          <Refunds pendingTotal={f.refunds.pending} onChange={refresh} />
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
              <option value="qpay">QPay тасалбар</option>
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
              <option value="refund">Буцаалт</option>
            </select>
          )}
        </div>
        <p className={a.muted} style={{ marginBottom: 10, fontSize: "0.85rem" }}>
          {filters.group === "rest"
            ? "Кодоор автоматаар таараагүй бүх гүйлгээ. Орлогыг ангилах эсвэл кодоор нь тасалбар/тэмцээнд холбох, зарлагын ангиллыг сонгоно."
            : filters.group === "auto"
              ? "Кодоор тасалбар, тэмцээний бүртгэлд автоматаар холбогдсон болон «qpay»-аар эхэлсэн гүйлгээ."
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

/** Буцаалт: урьдчилан бүртгэх (банкнаас мөнгө гарахаас өмнө) ба зарлагатай нийлээгүй буцаалтын жагсаалт. */
function Refunds({ pendingTotal, onChange }: { pendingTotal: { total: number; count: number }; onChange: () => void }) {
  const { authApi } = useAuth();
  const pending = useAdmin<RefundRow[]>("/admin/refunds/?pending=1");
  const [ask, confirmDialog] = useConfirm();
  const [code, setCode] = useState("");
  const [amount, setAmount] = useState("");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const p = await authApi<RefundPreview>(`/admin/refunds/preview/${qs({ code, amount })}`);
      const ok = await ask({
        title: `${p.code}-д ${money(amount)} буцаалт бүртгэх үү?`,
        message: `Орсон цэвэр дүн ${money(p.paid_amount)} / шаардлагатай ${money(p.amount_due)}. ${refundOutcome(p)}`,
        confirmLabel: "Бүртгэх",
        cancelLabel: "Болих",
      });
      if (!ok) return;
      await authApi("/admin/refunds/", { method: "POST", body: JSON.stringify({ code, amount, reason }) });
      setCode("");
      setAmount("");
      setReason("");
      pending.reload();
      onChange();
    } catch (err) {
      setError(apiMessage(err).replace(/^(code|detail): /, ""));
    } finally {
      setBusy(false);
    }
  };

  return (
    <details className={a.section} open={pendingTotal.count > 0}>
      {confirmDialog}
      <summary className={a.statLabel} style={{ cursor: "pointer" }}>
        Буцаалт{pendingTotal.count > 0 ? ` — зарлагатай нийлээгүй ${pendingTotal.count} (${money(pendingTotal.total)})` : ""}
      </summary>
      <div className={a.card} style={{ marginTop: 12 }}>
        <p className={a.muted} style={{ fontSize: "0.85rem", marginTop: 0 }}>
          Банкнаас мөнгө буцаахаас өмнө энд бүртгэж болно. Хуулгад буцаасан зарлага орж ирэхэд гүйлгээний мөрөн дээрх «Буцаалт»-аар
          ижил кодыг оруулбал энэ бүртгэлтэй нийлнэ. Мөнгө нь банкнаас аль хэдийн гарсан бол шууд зарлагын мөрөөс бүртгэнэ.
        </p>
        <form className={a.actions} onSubmit={submit}>
          <input
            className={`${a.input} ${a.mono}`}
            placeholder="Тасалбар / тэмцээний код"
            value={code}
            onChange={(e) => setCode(e.target.value.toUpperCase())}
            style={{ width: 170 }}
          />
          <input
            className={a.input}
            type="number"
            min={1}
            placeholder="Дүн (₮)"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            style={{ width: 130 }}
          />
          <input
            className={a.input}
            placeholder="Шалтгаан (ж: андуурч тасалбар авсан)"
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            style={{ flex: 1, minWidth: 220 }}
          />
          <button type="submit" className="btn btn-primary" disabled={busy || !code || !amount || !reason.trim()}>
            Буцаалт бүртгэх
          </button>
        </form>
        {error && <p className={a.error}>{error}</p>}
        {!!pending.data?.length && (
          <div className={a.tableWrap} style={{ marginTop: 12 }}>
            <table className={a.table}>
              <thead>
                <tr>
                  <th>Бүртгэсэн</th>
                  <th>Код</th>
                  <th className={a.num}>Дүн</th>
                  <th>Шалтгаан</th>
                </tr>
              </thead>
              <tbody>
                {pending.data.map((r) => (
                  <tr key={r.id}>
                    <td className={a.nowrap}>
                      {dateTime(r.created_at)}
                      <div className={a.muted} style={{ fontSize: "0.8rem" }}>
                        {r.created_by}
                      </div>
                    </td>
                    <td>
                      <span className={a.mono}>{r.code}</span>
                      <div className={a.muted} style={{ fontSize: "0.8rem" }}>
                        {r.kind_label} · {r.label}
                      </div>
                    </td>
                    <td className={a.num}>{money(r.amount)}</td>
                    <td>
                      {r.reason}
                      <div style={{ marginTop: 4 }}>
                        <Badge status="pending" label="Зарлагатай нийлээгүй" />
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </details>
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
  const [ask, confirmDialog] = useConfirm();
  // Утасны дугаараар таарсан бүртгэлийн кодыг урьдчилан бөглөнө — админ холбогдож тодруулаад «Холбох» дарна.
  const [code, setCode] = useState(txn.suggested_code ?? "");
  // Андуурсан төлбөрийг шилжүүлэх, зарлагыг буцаалт болгох жижиг маягтууд.
  const [mode, setMode] = useState<"" | "reassign" | "refund">("");
  const [target, setTarget] = useState("");
  const [reason, setReason] = useState("");
  const [purpose, setPurpose] = useState(txn.expense?.purpose ?? "");
  const [error, setError] = useState("");
  const unlinkedIncome = txn.direction === "in" && !txn.payment;
  const unclassified = unlinkedIncome && (txn.status === "unmatched" || txn.status === "review");
  const incomeValue = txn.status === "ignored" ? "excluded" : txn.status === "qpay" ? "qpay" : txn.income_category;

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

  const reassign = async (e: FormEvent) => {
    e.preventDefault();
    if (!txn.payment) return;
    const ok = await ask({
      title: `${money(txn.amount)}-г ${txn.payment.code} → ${target} руу шилжүүлэх үү?`,
      message:
        txn.payment.kind === "ticket"
          ? `${txn.payment.code} захиалгад төлбөр хүрэлцэхгүй болвол захиалга цуцлагдаж, тасалбарын QR хүчингүй болно. ${target}-ийн төлбөрийг дахин тооцно.`
          : `${txn.payment.code} бүртгэлд төлбөр хүрэлцэхгүй болвол «Төлбөр хүлээгдэж байна» болно. ${target}-ийн төлбөрийг дахин тооцно.`,
      confirmLabel: "Шилжүүлэх",
      cancelLabel: "Болих",
    });
    if (!ok) return;
    await post("reassign", { code: target, note: reason });
    setMode("");
  };

  const refund = async (e: FormEvent) => {
    e.preventDefault();
    let p: RefundPreview;
    try {
      p = await authApi<RefundPreview>(`/admin/refunds/preview/${qs({ code: target, amount: txn.amount, link: 1 })}`);
    } catch (err) {
      setError(apiMessage(err).replace(/^code: /, ""));
      return;
    }
    const ok = await ask({
      title: `Энэ зарлагыг ${p.code}-ийн буцаалт гэж бүртгэх үү?`,
      message: `Орсон цэвэр дүн ${money(p.paid_amount)} / шаардлагатай ${money(p.amount_due)}. ${refundOutcome(p)}`,
      confirmLabel: "Бүртгэх",
      cancelLabel: "Болих",
    });
    if (!ok) return;
    await post("refund", { code: target, reason });
    setMode("");
  };

  const smallForm = (onSubmit: (e: FormEvent) => void, label: string, reasonPlaceholder: string) => (
    <form className={a.actions} style={{ marginTop: 6 }} onSubmit={onSubmit}>
      <input
        className={`${a.input} ${a.mono}`}
        placeholder="Зөв код"
        value={target}
        onChange={(e) => setTarget(e.target.value.toUpperCase())}
        style={{ width: 120, minHeight: 34 }}
      />
      <input
        className={a.input}
        placeholder={reasonPlaceholder}
        value={reason}
        onChange={(e) => setReason(e.target.value)}
        style={{ width: 200, minHeight: 34 }}
      />
      <button type="submit" className={`btn btn-primary ${a.small}`} disabled={!target || (mode === "refund" && !reason.trim())}>
        {label}
      </button>
      <button type="button" className={`btn btn-ghost ${a.small}`} onClick={() => setMode("")}>
        Болих
      </button>
    </form>
  );

  return (
    <tr>
      <td className={a.nowrap}>{dateTime(txn.posted_at)}</td>
      <td className={a.num}>
        <strong className={txn.direction === "in" ? a.good : undefined}>
          {txn.direction === "in" ? "+" : "−"}
          {money(txn.amount)}
        </strong>
        {Number(txn.withheld_fee) > 0 && (
          <div className={a.muted} style={{ fontSize: "0.8rem" }}>
            + шимтгэл {money(txn.withheld_fee)} = {money(Number(txn.amount) + Number(txn.withheld_fee))}
          </div>
        )}
      </td>
      <td>
        {txn.description || "—"}
        <div className={a.muted} style={{ fontSize: "0.8rem" }}>
          {txn.counterparty}
        </div>
      </td>
      <td style={{ minWidth: 260 }}>
        {confirmDialog}
        {txn.payment && (
          <span>
            <Badge status="paid" label={txn.payment.kind_label} /> <span className={a.mono}>{txn.payment.code}</span>
            <div className={a.muted} style={{ fontSize: "0.8rem" }}>
              {txn.payment.label}
            </div>
            {txn.review_note && (
              <div className={a.muted} style={{ fontSize: "0.8rem" }}>
                {txn.review_note}
              </div>
            )}
            {mode === "reassign" ? (
              smallForm(reassign, "Шилжүүлэх", "Тайлбар (заавал биш)")
            ) : (
              <button type="button" className={`btn btn-ghost ${a.small}`} style={{ marginTop: 4 }} onClick={() => setMode("reassign")}>
                Өөр код руу шилжүүлэх
              </button>
            )}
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
              <option value="qpay">QPay тасалбар</option>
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

        {txn.refund && (
          <span>
            <Badge status="matched" label="Буцаалт" /> <span className={a.mono}>{txn.refund.code}</span>
            <div className={a.muted} style={{ fontSize: "0.8rem" }}>
              {txn.refund.kind_label} · {txn.refund.label} — {txn.refund.reason}
            </div>
          </span>
        )}

        {txn.expense && !txn.refund && (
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
            {mode === "refund" ? (
              smallForm(refund, "Буцаалт бүртгэх", "Шалтгаан")
            ) : (
              <button type="button" className={`btn btn-ghost ${a.small}`} style={{ marginTop: 4 }} onClick={() => setMode("refund")}>
                Буцаалт гэж бүртгэх
              </button>
            )}
          </>
        )}
        {error && <div className={a.error}>{error}</div>}
      </td>
    </tr>
  );
}
