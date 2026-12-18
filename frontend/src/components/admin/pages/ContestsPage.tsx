"use client";

import { Fragment, useState } from "react";
import { a, Badge, Empty, PageHead, Pager } from "@/components/admin/ui";
import { apiMessage, qs, useAdmin, type Page } from "@/components/admin/useAdmin";
import { useAuth } from "@/lib/auth";
import { downloadMaterial } from "@/lib/download";
import { dateTime, fromLocalInput, money, toLocalInput } from "@/lib/format";
import { useConfirm } from "@/components/ui/useConfirm";
import { COSPLAY_SLUG } from "@/lib/cosplayRules";
import type { ContestRules, MaterialFile, MaterialSlot } from "@/lib/api";
import ContestMaterialsEditor from "./ContestMaterialsEditor";
import ContestRulesEditor from "./ContestRulesEditor";
import ContestRulesEnEditor from "./ContestRulesEnEditor";

type Contest = {
  id: number;
  name: string;
  name_en: string;
  slug: string;
  rules: ContestRules;
  rules_en: ContestRules;
  form_type_label: string;
  /** Сайтаар бүртгэл авдаг эсэх — зөвхөн косплей тэмцээн */
  has_registration: boolean;
  fee: number;
  registration_open: boolean;
  registration_deadline: string | null;
  materials_deadline: string | null;
  material_slots: MaterialSlot[];
  max_teams: number | null;
  is_published: boolean;
  registered: number;
  paid: number;
  state: { code: "open" | "closed" | "expired" | "hidden"; label: string; hint: string };
  /** Өөрийн сайттай (OPTCG): энд зөвхөн бүртгэл нь харагдана, тохиргоог /<slug>/admin-аас засна. */
  separate_site: boolean;
};

const STATE_TONE: Record<Contest["state"]["code"], string> = {
  open: "paid",
  closed: "cancelled",
  expired: "review",
  hidden: "cancelled",
};

type Registration = {
  id: number;
  contest_name: string;
  team_name: string;
  contact_email: string;
  contact_phone: string;
  user_email: string;
  member_count: number;
  performance_label: string;
  members: { id: number; name: string; character: string; fandom: string }[];
  covered_members: number;
  payment_code: string;
  fee_per_member: number;
  amount_due: number;
  paid_amount: number;
  remaining_amount: number;
  materials_status: string;
  materials_status_label: string;
  materials_note: string;
  materials_submitted_at: string | null;
  files: MaterialFile[];
  status: string;
  status_label: string;
  created_at: string;
  paid_at: string | null;
  payments: { amount: number; posted_at: string; method: string; description: string }[];
  refunded_amount: number;
  refunds: { id: number; amount: number; reason: string; created_at: string; settled: boolean }[];
  /** Ганцаарчилсан (OPTCG): team_name нь тоглогчийн нэр, дүр/материалгүй. */
  is_individual: boolean;
  has_materials: boolean;
};

type Panel = { id: number; mode: "edit" | "registrations" } | null;

export default function ContestsAdminPage() {
  const contests = useAdmin<Contest[]>("/admin/contests/");
  const [adding, setAdding] = useState(false);
  const [panel, setPanel] = useState<Panel>(null);
  const selected = panel ? contests.data?.find((c) => c.id === panel.id) : undefined;

  // Нэг тэмцээнийг засах / бүртгэлийг нь харах
  if (panel && selected) {
    return (
      <>
        <PageHead
          title={selected.name}
          sub={
            panel.mode === "edit"
              ? "Тэмцээний тохиргоог засах"
              : `Энэ тэмцээнд бүртгүүлсэн ${selected.separate_site ? "тоглогчид" : "багууд"}`
          }
        >
          <button type="button" className="btn btn-ghost" onClick={() => setPanel(null)}>
            ← Тэмцээнүүд
          </button>
          {!selected.separate_site && (panel.mode === "registrations" || showsRegistrations(selected)) && (
            <button
              type="button"
              className="btn btn-ghost"
              onClick={() => setPanel({ id: selected.id, mode: panel.mode === "edit" ? "registrations" : "edit" })}
            >
              {panel.mode === "edit" ? "Бүртгэл харах" : "Засварлах"}
            </button>
          )}
        </PageHead>
        {panel.mode === "edit" && !selected.separate_site ? (
          <>
            <ContestCard contest={selected} onSaved={contests.reload} />
            {selected.has_registration && (
              <ContestMaterialsEditor
                key={`m-${selected.id}`}
                contestId={selected.id}
                slots={selected.material_slots}
                onSaved={contests.reload}
              />
            )}
            {selected.slug === COSPLAY_SLUG ? (
              <p className={a.muted} style={{ marginTop: 14, fontSize: "0.85rem" }}>
                Косплей тэмцээний удирдамжийн текст, шалгуур, шагнал сайтын кодонд тогтмол бичигдсэн тул эндээс
                засагдахгүй. Хураамж, хугацаа, багийн дээд тоо дээрх тохиргооноос сайтад харагдана.
              </p>
            ) : (
              <>
                <ContestRulesEditor key={selected.id} contestId={selected.id} rules={selected.rules} onSaved={contests.reload} />
                <ContestRulesEnEditor
                  // Монгол шалгуур, шагналын мөр өөрчлөгдвөл англи маягтыг шинэ мөрүүдээр дахин үүсгэнэ.
                  key={`en-${selected.id}-${JSON.stringify([selected.rules.criteria, selected.rules.prizes])}`}
                  contestId={selected.id}
                  mn={selected.rules}
                  en={selected.rules_en}
                  onSaved={contests.reload}
                />
              </>
            )}
          </>
        ) : (
          <Registrations contests={contests.data ?? []} contestId={selected.id} />
        )}
      </>
    );
  }

  return (
    <>
      <PageHead title="Тэмцээн" sub="Тэмцээнүүд — засварлах эсвэл бүртгүүлсэн багуудыг харах">
        <button type="button" className="btn btn-ghost" onClick={() => setAdding((v) => !v)}>
          {adding ? "Болих" : "+ Шинэ тэмцээн"}
        </button>
      </PageHead>

      {adding && (
        <NewContest
          onDone={() => {
            setAdding(false);
            contests.reload();
          }}
        />
      )}

      {contests.error && <p className={a.error}>{contests.error}</p>}
      <div className={a.grid2}>
        {contests.data?.map((c) => (
          <ContestSummary
            key={c.id}
            contest={c}
            onEdit={() => setPanel({ id: c.id, mode: "edit" })}
            onRegistrations={() => setPanel({ id: c.id, mode: "registrations" })}
          />
        ))}
      </div>
      {contests.data?.length === 0 && <Empty>Тэмцээн нэмээгүй байна.</Empty>}
    </>
  );
}

/** Бүртгэл авдаггүй тэмцээнд хуучин бүртгэл үлдсэн бол түүнийг харах боломжтой хэвээр байна. */
const showsRegistrations = (c: Contest) => c.has_registration || c.registered > 0;

function ContestHeader({ contest }: { contest: Contest }) {
  return (
    <>
      <div className={a.meterRow} style={{ marginBottom: 14 }}>
        <div>
          <strong style={{ fontSize: "1.1rem" }}>{contest.name}</strong>
          <div className={a.muted} style={{ fontSize: "0.82rem" }}>
            {contest.form_type_label} · {contest.separate_site ? `/${contest.slug}` : `/contest/${contest.slug}`}
          </div>
        </div>
        <div style={{ textAlign: "right" }}>
          <Badge status={STATE_TONE[contest.state.code]} label={contest.state.label} />
          {showsRegistrations(contest) && (
            <div className={a.muted} style={{ fontSize: "0.82rem", marginTop: 6 }}>
              Төлсөн {contest.paid} / {contest.registered}
              {contest.max_teams ? ` (дээд тал нь ${contest.max_teams})` : ""} {contest.separate_site ? "тоглогч" : "баг"}
            </div>
          )}
        </div>
      </div>
      <p className={a.muted} style={{ fontSize: "0.85rem", marginTop: -6, marginBottom: 14 }}>
        {contest.state.hint}
      </p>
    </>
  );
}

function ContestSummary({ contest, onEdit, onRegistrations }: { contest: Contest; onEdit: () => void; onRegistrations: () => void }) {
  return (
    <div className={a.card}>
      <ContestHeader contest={contest} />
      <p className={a.muted} style={{ fontSize: "0.85rem", marginBottom: 14 }}>
        Хураамж: {money(contest.fee)}
        {contest.has_registration && !contest.separate_site ? " / гишүүн" : ""}
        {contest.registration_deadline ? ` · Бүртгэл хаагдах: ${dateTime(contest.registration_deadline)}` : ""}
      </p>
      {contest.separate_site && (
        <p className={a.muted} style={{ fontSize: "0.85rem", marginBottom: 14 }}>
          Өөрийн тусдаа сайттай. Тохиргоог{" "}
          <a href={`/${contest.slug}/admin`} target="_blank" rel="noopener noreferrer">
            /{contest.slug}/admin
          </a>{" "}
          хуудаснаас засна.
        </p>
      )}
      <div className={a.actions}>
        {!contest.separate_site && (
          <button type="button" className="btn btn-ghost" onClick={onEdit}>
            Засварлах
          </button>
        )}
        {showsRegistrations(contest) && (
          <button type="button" className="btn btn-primary" onClick={onRegistrations}>
            Бүртгэл харах ({contest.registered})
          </button>
        )}
      </div>
    </div>
  );
}

function ContestCard({ contest, onSaved }: { contest: Contest; onSaved: () => void }) {
  const { authApi } = useAuth();
  const [form, setForm] = useState({
    name_en: contest.name_en,
    fee: String(contest.fee),
    registration_open: contest.registration_open,
    registration_deadline: toLocalInput(contest.registration_deadline),
    materials_deadline: toLocalInput(contest.materials_deadline),
    max_teams: contest.max_teams === null ? "" : String(contest.max_teams),
    is_published: contest.is_published,
  });
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const save = async () => {
    setBusy(true);
    setMsg(null);
    try {
      await authApi(`/admin/contests/${contest.id}/`, {
        method: "PATCH",
        body: JSON.stringify({
          name_en: form.name_en,
          fee: Number(form.fee || 0),
          registration_deadline: fromLocalInput(form.registration_deadline),
          is_published: form.is_published,
          // Бүртгэлийн тохиргоо зөвхөн косплей тэмцээнд
          ...(contest.has_registration && {
            registration_open: form.registration_open,
            materials_deadline: fromLocalInput(form.materials_deadline),
            max_teams: form.max_teams === "" ? null : Number(form.max_teams),
          }),
        }),
      });
      setMsg({ ok: true, text: "Хадгалагдлаа." });
      onSaved();
    } catch (e) {
      setMsg({ ok: false, text: apiMessage(e) });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className={a.card}>
      <ContestHeader contest={contest} />
      <div className={a.form}>
        <label>
          Нэр (англи)
          <input
            className={a.input}
            value={form.name_en}
            maxLength={150}
            placeholder={contest.name}
            onChange={(e) => setForm({ ...form, name_en: e.target.value })}
          />
        </label>
        <label>
          {contest.has_registration ? "Хураамж, нэг гишүүнд (₮)" : "Хураамж (₮)"}
          <input
            className={a.input}
            type="number"
            min={0}
            step={1000}
            value={form.fee}
            onChange={(e) => setForm({ ...form, fee: e.target.value })}
          />
        </label>
        <label>
          Бүртгэл хаагдах
          <input
            className={a.input}
            type="datetime-local"
            value={form.registration_deadline}
            onChange={(e) => setForm({ ...form, registration_deadline: e.target.value })}
          />
        </label>
        {contest.has_registration && (
          <>
            <label>
              Материал байршуулах хугацаа
              <input
                className={a.input}
                type="datetime-local"
                value={form.materials_deadline}
                onChange={(e) => setForm({ ...form, materials_deadline: e.target.value })}
              />
            </label>
            <label>
              Багийн дээд тоо
              <input
                className={a.input}
                type="number"
                min={1}
                placeholder="Хязгааргүй"
                value={form.max_teams}
                onChange={(e) => setForm({ ...form, max_teams: e.target.value })}
              />
            </label>
            <label className={a.check}>
              <input
                type="checkbox"
                checked={form.registration_open}
                onChange={(e) => setForm({ ...form, registration_open: e.target.checked })}
              />
              Бүртгэл нээлттэй
            </label>
          </>
        )}
        <label className={a.check}>
          <input
            type="checkbox"
            checked={form.is_published}
            onChange={(e) => setForm({ ...form, is_published: e.target.checked })}
          />
          Сайтад харуулах
        </label>
        <div className={`${a.actions} ${a.wide}`}>
          <button type="button" className="btn btn-primary" onClick={save} disabled={busy}>
            Хадгалах
          </button>
          {msg && <span className={msg.ok ? a.ok : a.error}>{msg.text}</span>}
        </div>
      </div>
      {contest.has_registration && form.registration_open && Number(form.fee || 0) === 0 && (
        <p className={a.error} style={{ marginTop: 10 }}>
          Анхаар: хураамж 0₮ үед бүртгэл шууд «төлсөн» болно.
        </p>
      )}
    </div>
  );
}

function NewContest({ onDone }: { onDone: () => void }) {
  const { authApi } = useAuth();
  const [form, setForm] = useState({ name: "", name_en: "", slug: "", fee: "0" });
  const [error, setError] = useState("");

  const submit = async () => {
    setError("");
    try {
      await authApi("/admin/contests/", {
        method: "POST",
        // Сайтаар зөвхөн косплей тэмцээн бүртгэл авдаг тул шинэ тэмцээн үргэлж «Зөвхөн удирдамж» байна.
        body: JSON.stringify({ ...form, fee: Number(form.fee || 0), form_type: "announcement", registration_open: false }),
      });
      onDone();
    } catch (e) {
      setError(apiMessage(e));
    }
  };

  return (
    <div className={a.card} style={{ marginBottom: 12 }}>
      <div className={a.form}>
        <label>
          Нэр
          <input className={a.input} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        </label>
        <label>
          Нэр (англи)
          <input className={a.input} value={form.name_en} onChange={(e) => setForm({ ...form, name_en: e.target.value })} />
        </label>
        <label>
          URL нэр (латин, жишээ: solo)
          <input className={a.input} value={form.slug} onChange={(e) => setForm({ ...form, slug: e.target.value })} />
        </label>
        <label>
          Хураамж (₮)
          <input
            className={a.input}
            type="number"
            min={0}
            value={form.fee}
            onChange={(e) => setForm({ ...form, fee: e.target.value })}
          />
        </label>
        <div className={a.actions}>
          <button type="button" className="btn btn-primary" onClick={submit}>
            Үүсгэх
          </button>
        </div>
      </div>
      <p className={a.muted} style={{ marginTop: 10, fontSize: "0.82rem" }}>
        Сайтаар зөвхөн косплей тэмцээний бүртгэл авна. Шинэ тэмцээний (карт тоглоом, дуу гэх мэт) зөвхөн
        удирдамж нь сайтад харагдана.
      </p>
      {error && <p className={a.error}>{error}</p>}
    </div>
  );
}

function Registrations({ contests, contestId }: { contests: Contest[]; contestId?: number }) {
  const { authApi } = useAuth();
  const [ask, confirmDialog] = useConfirm();
  const [filters, setFilters] = useState({ contest: contestId ? String(contestId) : "", status: "", materials_status: "", q: "" });
  // Ганцаарчилсан тэмцээний (OPTCG) жагсаалтад баг, үзүүлбэр, материалын багана хэрэггүй.
  const solo = contests.find((c) => String(c.id) === filters.contest)?.separate_site ?? false;
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState<number | null>(null);
  const list = useAdmin<Page<Registration>>(`/admin/registrations/${qs({ ...filters, page })}`);
  const [error, setError] = useState("");

  const setFilter = (k: keyof typeof filters, v: string) => {
    setFilters({ ...filters, [k]: v });
    setPage(1);
  };

  const cancel = async (r: Registration) => {
    if (!(await ask({ title: "Бүртгэл цуцлах уу?", message: `«${r.team_name}» ${r.is_individual ? "тоглогчийн" : "багийн"} бүртгэл цуцлагдана.`, confirmLabel: "Цуцлах" }))) return;
    setError("");
    try {
      await authApi(`/admin/registrations/${r.id}/cancel/`, { method: "POST" });
      list.reload();
    } catch (e) {
      setError(apiMessage(e));
    }
  };

  const reactivate = async (r: Registration) => {
    if (
      !(await ask({
        title: "Бүртгэл сэргээх үү?",
        message: `«${r.team_name}» бүртгэл сэргэнэ. Орсон цэвэр төлбөр хураамжид хүрвэл «Төлбөр баталгаажсан», үгүй бол «Төлбөр хүлээгдэж байна» болно.`,
        confirmLabel: "Сэргээх",
      }))
    )
      return;
    setError("");
    try {
      await authApi(`/admin/registrations/${r.id}/reactivate/`, { method: "POST" });
      list.reload();
    } catch (e) {
      setError(apiMessage(e));
    }
  };

  return (
    <section className={a.section}>
      {confirmDialog}
      {!contestId && <h2>Бүртгэлүүд</h2>}
      <div className={a.toolbar}>
        <input
          className={a.input}
          type="search"
          placeholder={solo ? "Тоглогч, код, утас..." : "Баг, код, утас, гишүүний нэр..."}
          value={filters.q}
          onChange={(e) => setFilter("q", e.target.value)}
        />
        {!contestId && (
          <select className={a.select} value={filters.contest} onChange={(e) => setFilter("contest", e.target.value)}>
            <option value="">Бүх тэмцээн</option>
            {contests.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        )}
        <select className={a.select} value={filters.status} onChange={(e) => setFilter("status", e.target.value)}>
          <option value="">Бүх төлөв</option>
          <option value="pending">Төлбөр хүлээгдэж байна</option>
          <option value="paid">Төлбөр баталгаажсан</option>
          <option value="cancelled">Цуцлагдсан</option>
        </select>
        {!solo && (
          <select
            className={a.select}
            value={filters.materials_status}
            onChange={(e) => setFilter("materials_status", e.target.value)}
          >
            <option value="">Материал: бүгд</option>
            <option value="none">Илгээгээгүй</option>
            <option value="submitted">Хянах шаардлагатай</option>
            <option value="approved">Баталгаажсан</option>
            <option value="rejected">Засах шаардлагатай</option>
          </select>
        )}
      </div>
      {error && <p className={a.error}>{error}</p>}
      <div className={a.tableWrap}>
        <table className={a.table}>
          <thead>
            <tr>
              <th>{solo ? "Тоглогч" : "Баг"}</th>
              <th>Тэмцээн</th>
              {!solo && <th className={a.num}>Гишүүд</th>}
              {!solo && <th>Үзүүлбэр</th>}
              <th>Холбоо барих</th>
              <th>Код</th>
              <th className={a.num}>Төлсөн / Дүн</th>
              <th>Төлөв</th>
              {!solo && <th>Материал</th>}
              <th>Огноо</th>
            </tr>
          </thead>
          <tbody>
            {list.data?.results.map((r) => (
              <Fragment key={r.id}>
                <tr
                  className={`${a.clickable} ${open === r.id ? a.expanded : ""}`}
                  onClick={() => setOpen(open === r.id ? null : r.id)}
                >
                  <td>
                    <strong>{r.team_name}</strong>
                  </td>
                  <td>{r.contest_name}</td>
                  {!solo && <td className={a.num}>{r.member_count}</td>}
                  {!solo && <td className={a.nowrap}>{r.performance_label}</td>}
                  <td>
                    {r.contact_phone}
                    <br />
                    <span className={a.muted}>{r.contact_email}</span>
                  </td>
                  <td className={a.mono}>{r.payment_code}</td>
                  <td className={a.num}>
                    {money(r.paid_amount)} / {money(r.amount_due)}
                  </td>
                  <td>
                    <Badge status={r.status} label={r.status_label} />
                  </td>
                  {!solo && (
                    <td>
                      {r.has_materials ? (
                        <Badge status={MATERIAL_TONE[r.materials_status]} label={r.materials_status_label} />
                      ) : (
                        <span className={a.muted}>—</span>
                      )}
                    </td>
                  )}
                  <td className={a.nowrap}>{dateTime(r.created_at)}</td>
                </tr>
                {open === r.id && (
                  <tr className={a.expanded}>
                    <td colSpan={solo ? 7 : 10}>
                      <div className={a.detail}>
                        {r.is_individual ? (
                          <div>
                            <h3>Тоглогч · {money(r.amount_due)}</h3>
                            <p>
                              <strong>{r.team_name}</strong>
                            </p>
                            <p className={a.muted} style={{ marginTop: 8, fontSize: "0.82rem" }}>
                              Код: <span className={a.mono}>{r.payment_code}</span> · Үлдэгдэл {money(r.remaining_amount)}
                            </p>
                          </div>
                        ) : (
                          <div>
                            <h3>Гишүүд · {money(r.fee_per_member)} / гишүүн</h3>
                            <ol className={a.list} style={{ listStyle: "decimal", paddingLeft: 18 }}>
                              {r.members.map((m) => (
                                <li key={m.id}>
                                  <strong>{m.name}</strong> — {m.character} <span className={a.muted}>({m.fandom})</span>
                                </li>
                              ))}
                            </ol>
                            <p className={a.muted} style={{ marginTop: 8, fontSize: "0.82rem" }}>
                              Багийн код: <span className={a.mono}>{r.payment_code}</span> · {r.covered_members}/
                              {r.members.length} гишүүний хураамж орсон · Үлдэгдэл {money(r.remaining_amount)}
                            </p>
                          </div>
                        )}
                        <div>
                          <h3>Төлбөр</h3>
                          {r.payments.length === 0 ? (
                            <p className={a.muted}>Төлбөр ороогүй.</p>
                          ) : (
                            <ul className={a.list}>
                              {r.payments.map((p, i) => (
                                <li key={i}>
                                  {dateTime(p.posted_at)} · <strong>{money(p.amount)}</strong> · {p.method}
                                  <br />
                                  <span className={a.muted}>{p.description}</span>
                                </li>
                              ))}
                            </ul>
                          )}
                          {r.refunds.length > 0 && (
                            <ul className={a.list} style={{ marginTop: 6 }}>
                              {r.refunds.map((rf) => (
                                <li key={rf.id}>
                                  {dateTime(rf.created_at)} · <strong>−{money(rf.amount)}</strong> · Буцаалт
                                  {!rf.settled && <span className={a.muted}> (зарлагатай нийлээгүй)</span>}
                                  <br />
                                  <span className={a.muted}>{rf.reason}</span>
                                </li>
                              ))}
                            </ul>
                          )}
                          <p className={a.muted} style={{ marginTop: 10, fontSize: "0.82rem" }}>
                            Бүртгүүлсэн хэрэглэгч: {r.user_email || "—"}
                          </p>
                        </div>
                        {!r.has_materials ? null : r.status === "cancelled" ? (
                          <div>
                            <h3>Материал</h3>
                            <p className={a.muted}>Бүртгэл цуцлагдсан тул хянах шаардлагагүй.</p>
                          </div>
                        ) : (
                          <Materials reg={r} onChange={list.reload} />
                        )}
                        {r.status === "pending" && (
                          <div>
                            <h3>Үйлдэл</h3>
                            <button type="button" className={`btn btn-ghost ${a.small}`} onClick={() => cancel(r)}>
                              Бүртгэл цуцлах
                            </button>
                          </div>
                        )}
                        {r.status === "cancelled" && (
                          <div>
                            <h3>Үйлдэл</h3>
                            <button type="button" className={`btn btn-ghost ${a.small}`} onClick={() => reactivate(r)}>
                              Бүртгэл сэргээх
                            </button>
                          </div>
                        )}
                      </div>
                    </td>
                  </tr>
                )}
              </Fragment>
            ))}
          </tbody>
        </table>
        {list.data && list.data.results.length === 0 && <Empty>Бүртгэл алга.</Empty>}
      </div>
      {list.data && <Pager page={page} count={list.data.count} onPage={setPage} />}
    </section>
  );
}

const MATERIAL_TONE: Record<string, string> = {
  none: "cancelled",
  submitted: "pending",
  approved: "paid",
  rejected: "review",
};

function Materials({ reg, onChange }: { reg: Registration; onChange: () => void }) {
  const { authApi } = useAuth();
  const [note, setNote] = useState(reg.materials_note);
  const [error, setError] = useState("");

  const download = async (kind: string) => {
    setError("");
    try {
      await downloadMaterial(authApi, reg.id, kind);
    } catch (e) {
      setError(apiMessage(e));
    }
  };

  const review = async (status: "approved" | "rejected") => {
    setError("");
    try {
      await authApi(`/admin/registrations/${reg.id}/materials-review/`, {
        method: "POST",
        body: JSON.stringify({ status, note }),
      });
      onChange();
    } catch (e) {
      setError(apiMessage(e));
    }
  };

  return (
    <div>
      <h3>Материал</h3>
      <p>
        <Badge status={MATERIAL_TONE[reg.materials_status]} label={reg.materials_status_label} />
        {reg.materials_submitted_at && <span className={a.muted}> · {dateTime(reg.materials_submitted_at)}</span>}
      </p>
      {reg.files.length > 0 && (
        <>
          <div className={a.actions} style={{ margin: "10px 0" }}>
            {reg.files.map((f) => (
              <button key={f.key} type="button" className={`btn btn-ghost ${a.small}`} onClick={() => download(f.key)}>
                {f.label} татах
              </button>
            ))}
          </div>
          <input
            className={a.input}
            style={{ width: "100%" }}
            placeholder="Тайлбар (буцаах бол заавал — багийн имэйл, утас руу илгээгдэнэ)"
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
          <div className={a.actions} style={{ marginTop: 8 }}>
            <button type="button" className={`btn btn-primary ${a.small}`} onClick={() => review("approved")}>
              Баталгаажуулах
            </button>
            <button type="button" className={`btn btn-ghost ${a.small}`} onClick={() => review("rejected")}>
              Засуулахаар буцаах
            </button>
          </div>
        </>
      )}
      {error && <p className={a.error}>{error}</p>}
    </div>
  );
}
