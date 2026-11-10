"use client";

import { useRef, useState, type FormEvent } from "react";
import { a, Badge, Empty, PageHead, Pager } from "@/components/admin/ui";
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
  rows_total: number;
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
  payment: { kind: string; kind_label: string; code: string; label: string } | null;
};

export default function PaymentsAdminPage() {
  const statements = useAdmin<Page<Statement>>("/admin/statements/");
  const [txVersion, setTxVersion] = useState(0);

  return (
    <>
      <PageHead
        title="Төлбөр, хуулга"
        sub="Банкны хуулга оруулахад гүйлгээний утгаас төлбөрийн кодыг (T… / C…) хайж автоматаар баталгаажуулна."
      />
      <Upload
        onImported={() => {
          statements.reload();
          setTxVersion((v) => v + 1);
        }}
      />
      <Transactions key={txVersion} />

      <section className={a.section}>
        <h2>Оруулсан хуулгууд</h2>
        <div className={a.tableWrap}>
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
      </section>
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
        Худалдаа хөгжлийн банкны «Депозит дансны хуулга» (.xlsx). Хаан банкны хуулгыг ч танина. Үлдэгдлийн гинж, нийт дүн, дансны дугаарыг шалгаж,
        алдаатай бол бүхэлд нь буцаана. Өмнө орсон гүйлгээ давхардахгүй.
      </p>
      {result && (
        <div className={a.ok} style={{ marginTop: 10 }}>
          Шинэ {result.new} гүйлгээ (давхардсан {result.duplicates} алгассан) · Төлбөрт холбогдсон {result.matched} ·
          Шалгах {result.review} · Тохироогүй орлого {result.unmatched} · Зарлага {result.expenses}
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

function Transactions() {
  const [filters, setFilters] = useState({ direction: "in", status: "", q: "" });
  const [page, setPage] = useState(1);
  const list = useAdmin<Page<Txn>>(`/admin/transactions/${qs({ ...filters, page })}`);

  const setFilter = (k: keyof typeof filters, v: string) => {
    setFilters({ ...filters, [k]: v });
    setPage(1);
  };

  return (
    <section className={a.section}>
      <h2>Гүйлгээнүүд</h2>
      <div className={a.toolbar}>
        <input
          className={a.input}
          type="search"
          placeholder="Гүйлгээний утга, данс..."
          value={filters.q}
          onChange={(e) => setFilter("q", e.target.value)}
        />
        <select className={a.select} value={filters.direction} onChange={(e) => setFilter("direction", e.target.value)}>
          <option value="in">Орлого</option>
          <option value="out">Зарлага</option>
          <option value="">Бүгд</option>
        </select>
        <select className={a.select} value={filters.status} onChange={(e) => setFilter("status", e.target.value)}>
          <option value="">Бүх төлөв</option>
          <option value="unmatched">Тохироогүй орлого</option>
          <option value="review">Шалгах шаардлагатай</option>
          <option value="matched">Төлбөрт холбогдсон</option>
          <option value="ignored">Хамааралгүй орлого</option>
        </select>
      </div>
      <div className={a.tableWrap}>
        <table className={a.table}>
          <thead>
            <tr>
              <th>Огноо</th>
              <th className={a.num}>Дүн</th>
              <th>Гүйлгээний утга</th>
              <th>Төлөв</th>
              <th>Холболт / Үйлдэл</th>
            </tr>
          </thead>
          <tbody>
            {list.data?.results.map((t) => (
              <TxnRow key={t.id} txn={t} onChange={list.reload} />
            ))}
          </tbody>
        </table>
        {list.data && list.data.results.length === 0 && <Empty>Гүйлгээ алга.</Empty>}
      </div>
      {list.data && <Pager page={page} count={list.data.count} onPage={setPage} />}
    </section>
  );
}

function TxnRow({ txn, onChange }: { txn: Txn; onChange: () => void }) {
  const { authApi } = useAuth();
  // Утасны дугаараар таарсан бүртгэлийн кодыг урьдчилан бөглөнө — админ холбогдож тодруулаад «Холбох» дарна.
  const [code, setCode] = useState(txn.suggested_code ?? "");
  const [error, setError] = useState("");
  const actionable = txn.direction === "in" && !txn.payment && txn.status !== "ignored";

  const post = async (action: string, body?: object) => {
    setError("");
    try {
      await authApi(`/admin/transactions/${txn.id}/${action}/`, {
        method: "POST",
        body: body ? JSON.stringify(body) : undefined,
      });
      onChange();
    } catch (e) {
      setError(apiMessage(e).replace(/^code: /, ""));
    }
  };

  return (
    <tr>
      <td className={a.nowrap}>{dateTime(txn.posted_at)}</td>
      <td className={a.num}>
        {txn.direction === "in" ? "+" : "−"}
        {money(txn.amount)}
      </td>
      <td>
        {txn.description || "—"}
        <div className={a.muted} style={{ fontSize: "0.8rem" }}>
          {txn.counterparty}
        </div>
      </td>
      <td>
        <Badge status={txn.status} label={txn.status_label} />
        {txn.review_note && (
          <div className={a.muted} style={{ fontSize: "0.8rem", marginTop: 4 }}>
            {txn.review_note}
          </div>
        )}
      </td>
      <td>
        {txn.payment && (
          <span>
            {txn.payment.kind_label}: <span className={a.mono}>{txn.payment.code}</span>
            <div className={a.muted} style={{ fontSize: "0.8rem" }}>
              {txn.payment.label}
            </div>
          </span>
        )}
        {actionable && (
          <form
            className={a.actions}
            onSubmit={(e) => {
              e.preventDefault();
              void post("match", { code });
            }}
          >
            <input
              className={`${a.input} ${a.mono}`}
              placeholder="T… / C… код"
              value={code}
              onChange={(e) => setCode(e.target.value.toUpperCase())}
              style={{ width: 130, minHeight: 34 }}
            />
            <button type="submit" className={`btn btn-primary ${a.small}`} disabled={!code}>
              {txn.suggested_code && code === txn.suggested_code ? "Санал болгосонтой холбох" : "Холбох"}
            </button>
            <button type="button" className={`btn btn-ghost ${a.small}`} onClick={() => post("ignore")}>
              Хамааралгүй
            </button>
          </form>
        )}
        {error && <div className={a.error}>{error}</div>}
      </td>
    </tr>
  );
}
