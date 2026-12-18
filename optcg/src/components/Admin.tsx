"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ApiError, errorText, type AdminData, type Player, type Rules, type Settings } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateTime, fromLocalInput, money, toLocalInput } from "@/lib/format";
import ConfirmDialog from "./ConfirmDialog";
import Field, { FormError } from "./Field";
import Header from "./Header";
import s from "./Admin.module.css";

/** Алдааны эхний ойлгомжтой текст. */
function message(e: unknown) {
  if (!(e instanceof ApiError)) return "Алдаа гарлаа.";
  return Object.values(e.errors).map(errorText).find(Boolean) ?? "Алдаа гарлаа.";
}

/** Зохион байгуулагчийн самбар: тоглогчид, тэмцээний тохиргоо. Төлбөрийн хуулга xmas2026-ийн админд орно. */
export default function Admin() {
  const { user, ready, openAuth, authApi } = useAuth();
  const [data, setData] = useState<AdminData | null>(null);
  const [error, setError] = useState("");
  const allowed = !!user && (user.is_staff || user.is_contest_manager);

  const load = useCallback(
    () => authApi<AdminData>("/optcg/admin/").then(setData).catch((e) => setError(message(e))),
    [authApi],
  );
  useEffect(() => {
    if (allowed) void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [allowed]);

  return (
    <>
      <Header />
      <main className={s.page}>
        <h1>Зохион байгуулагчийн самбар</h1>
        {!ready ? (
          <p>Ачаалж байна...</p>
        ) : !user ? (
          <>
            <p>Админ эсвэл тэмцээн хариуцагчийн эрхтэй бүртгэлээрээ нэвтэрнэ үү.</p>
            <button type="button" className="btn btn-primary" onClick={() => openAuth("login")}>Нэвтрэх</button>
          </>
        ) : !allowed ? (
          <p>Танд энэ хуудсыг үзэх эрх алга.</p>
        ) : (
          <>
            <FormError>{error}</FormError>
            {data ? (
              <>
                <Players players={data.players} max={data.settings.max_teams} canEdit={data.can_edit} onChanged={load} />
                {data.can_edit && <SettingsForm settings={data.settings} onSaved={load} />}
              </>
            ) : (
              !error && <p>Ачаалж байна...</p>
            )}
          </>
        )}
      </main>
    </>
  );
}

function Players({ players, max, canEdit, onChanged }: { players: Player[]; max: number | null; canEdit: boolean; onChanged: () => void }) {
  const { authApi } = useAuth();
  const [q, setQ] = useState("");
  const [cancel, setCancel] = useState<Player | null>(null);
  const [error, setError] = useState("");
  const active = players.filter((p) => p.status !== "cancelled");
  const term = q.trim().toLowerCase();
  const shown = players.filter((p) => [p.name, p.phone, p.email, p.payment_code].join(" ").toLowerCase().includes(term));

  const doCancel = async () => {
    if (!cancel) return;
    setError("");
    try {
      await authApi(`/optcg/admin/registrations/${cancel.id}/cancel/`, { method: "POST" });
      onChanged();
    } catch (e) {
      setError(message(e));
    }
    setCancel(null);
  };

  // Цуцлагдсан бүртгэлийг сэргээнэ: орсон төлбөр хүрвэл «Төлсөн», үгүй бол «Төлбөр хүлээгдэж байна».
  const restore = async (p: Player) => {
    setError("");
    try {
      await authApi(`/optcg/admin/registrations/${p.id}/restore/`, { method: "POST" });
      onChanged();
    } catch (e) {
      setError(message(e));
    }
  };

  return (
    <section className={s.section}>
      <h2>Тоглогчид</h2>
      <p>
        Бүртгүүлсэн {active.length}{max ? ` / ${max}` : ""}, төлбөр баталгаажсан {active.filter((p) => p.status === "paid").length}
      </p>
      <Field label="Хайх">
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Нэр, утас, код" />
      </Field>
      <FormError>{error}</FormError>
      {shown.length === 0 ? (
        <p>{players.length ? "Хайлтад тохирох тоглогч алга." : "Одоогоор бүртгүүлсэн тоглогч алга."}</p>
      ) : (
        <div className={s.tableWrap}>
          <table>
            <thead>
              <tr>
                <th>№</th><th>Нэр</th><th>Холбоо барих</th><th>Код</th><th>Төлсөн</th><th>Төлөв</th><th>Бүртгүүлсэн</th>
                {canEdit && <th><span className={s.sr}>Үйлдэл</span></th>}
              </tr>
            </thead>
            <tbody>
              {shown.map((p) => (
                <tr key={p.id} data-status={p.status}>
                  <td>{p.status === "cancelled" ? "" : active.indexOf(p) + 1}</td>
                  <td><strong>{p.name}</strong></td>
                  <td>{p.phone}<br />{p.email}</td>
                  <td>{p.payment_code}</td>
                  <td>{money(p.paid_amount)} / {money(p.amount_due)}</td>
                  <td>{p.status_label}</td>
                  <td>{dateTime(p.created_at)}</td>
                  {canEdit && (
                    <td>
                      {p.status === "pending" && (
                        <button type="button" className={s.link} onClick={() => setCancel(p)}>Цуцлах</button>
                      )}
                      {p.status === "cancelled" && (
                        <button type="button" className={s.link} onClick={() => restore(p)}>Сэргээх</button>
                      )}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <ConfirmDialog
        open={!!cancel}
        title="Бүртгэл цуцлах уу?"
        message={cancel ? `${cancel.name} тоглогчийн бүртгэл цуцлагдаж, суудал нь чөлөөлөгдөнө.` : ""}
        confirmLabel="Бүртгэл цуцлах"
        onCancel={() => setCancel(null)}
        onConfirm={doCancel}
      />
    </section>
  );
}

const PLACES = [1, 2, 3];
const lines = (v: string) => v.split("\n").map((x) => x.trim()).filter(Boolean);
const textRules = (r: Rules) => ({ lead: r.lead, format_title: r.format_title, requirements: r.requirements.join("\n") });

function SettingsForm({ settings, onSaved }: { settings: Settings; onSaved: () => void }) {
  const { authApi } = useAuth();
  const [form, setForm] = useState({
    registration_open: settings.registration_open,
    fee: String(settings.fee),
    max_teams: settings.max_teams === null ? "" : String(settings.max_teams),
    deadline: toLocalInput(settings.registration_deadline),
  });
  const [mn, setMn] = useState(() => textRules(settings.rules));
  const [en, setEn] = useState(() => textRules(settings.rules_en));
  const [prizes, setPrizes] = useState(() =>
    PLACES.map((place) => {
      const p = settings.rules.prizes.find((x) => x.place === place);
      return { amount: p?.amount ? String(p.amount) : "", extras: p?.extras.join(", ") ?? "" };
    }),
  );
  const [state, setState] = useState<{ busy?: boolean; ok?: boolean; error?: string }>({});

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setState({ busy: true });
    const prizeRows = PLACES.map((place, i) => ({
      place,
      amount: Number(prizes[i].amount || 0),
      extras: prizes[i].extras.split(",").map((x) => x.trim()).filter(Boolean),
    })).filter((p) => p.amount > 0 || p.extras.length > 0);
    // Энд харагддаггүй (4-р байраас доош) шагналыг хэвээр үлдээнэ.
    const otherPrizes = settings.rules.prizes.filter((p) => !PLACES.includes(p.place));
    try {
      await authApi("/optcg/admin/", {
        method: "PATCH",
        body: JSON.stringify({
          registration_open: form.registration_open,
          fee: Number(form.fee || 0),
          max_teams: form.max_teams === "" ? null : Number(form.max_teams),
          registration_deadline: fromLocalInput(form.deadline),
          rules: { ...mn, requirements: lines(mn.requirements), prizes: [...prizeRows, ...otherPrizes] },
          rules_en: { ...en, requirements: lines(en.requirements) },
        }),
      });
      setState({ ok: true });
      onSaved();
    } catch (err) {
      setState({ error: message(err) });
    }
  };

  const ruleFields = (title: string, v: typeof mn, set: (v: typeof mn) => void) => (
    <fieldset className={s.rules}>
      <legend>{title}</legend>
      <Field label="Танилцуулга"><textarea value={v.lead} onChange={(e) => set({ ...v, lead: e.target.value })} /></Field>
      <Field label="Тоглох хэлбэр"><input value={v.format_title} onChange={(e) => set({ ...v, format_title: e.target.value })} /></Field>
      <Field label="Дүрэм (мөр бүрт нэг)"><textarea rows={6} value={v.requirements} onChange={(e) => set({ ...v, requirements: e.target.value })} /></Field>
    </fieldset>
  );

  return (
    <section className={s.section}>
      <h2>Тохиргоо</h2>
      <form className={s.form} onSubmit={submit}>
        <label className={s.check}>
          <input type="checkbox" checked={form.registration_open} onChange={(e) => setForm({ ...form, registration_open: e.target.checked })} />
          Бүртгэл нээлттэй
        </label>
        <div className={s.cols}>
          <Field label="Хураамж (₮)">
            <input type="number" min={0} step={1000} value={form.fee} onChange={(e) => setForm({ ...form, fee: e.target.value })} />
          </Field>
          <Field label="Тоглогчийн дээд тоо">
            <input type="number" min={1} value={form.max_teams} placeholder="Хязгааргүй" onChange={(e) => setForm({ ...form, max_teams: e.target.value })} />
          </Field>
          <Field label="Бүртгэл хаагдах">
            <input type="datetime-local" value={form.deadline} onChange={(e) => setForm({ ...form, deadline: e.target.value })} />
          </Field>
        </div>
        {form.registration_open && Number(form.fee || 0) === 0 && (
          <FormError>Хураамж 0₮ үед бүртгэл шууд төлбөр баталгаажсан болно.</FormError>
        )}
        <p>Swiss, Top 4, Standard battle, Block 1 болон proxy картын хориг сайтад байнга харагдана. Энд зөвхөн нэмэлт дүрмээ бичнэ. Хоосон үлдээсэн хэсэг сайтад харагдахгүй. Англи нь хоосон бол монголоороо харагдана.</p>
        <div className={s.cols}>
          {ruleFields("Дүрэм (монгол)", mn, setMn)}
          {ruleFields("Дүрэм (англи)", en, setEn)}
        </div>
        <fieldset className={s.rules}>
          <legend>Шагнал</legend>
          {PLACES.map((place, i) => (
            <div key={place} className={s.cols}>
              <Field label={`${place}-р байр (₮)`}>
                <input type="number" min={0} value={prizes[i].amount} onChange={(e) => setPrizes(prizes.map((p, j) => (j === i ? { ...p, amount: e.target.value } : p)))} />
              </Field>
              <Field label="Нэмэлт шагнал (таслалаар)">
                <input value={prizes[i].extras} onChange={(e) => setPrizes(prizes.map((p, j) => (j === i ? { ...p, extras: e.target.value } : p)))} />
              </Field>
            </div>
          ))}
        </fieldset>
        <FormError>{state.error}</FormError>
        <div className={s.save}>
          <button type="submit" className="btn btn-primary" disabled={state.busy}>Хадгалах</button>
          {state.ok && <span role="status">Хадгалагдлаа.</span>}
        </div>
      </form>
    </section>
  );
}
