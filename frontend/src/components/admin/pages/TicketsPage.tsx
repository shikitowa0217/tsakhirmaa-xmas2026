"use client";

import { Fragment, useEffect, useState, type FormEvent } from "react";
import { a, Badge, Empty, PageHead, Pager } from "@/components/admin/ui";
import { apiMessage, qs, useAdmin, type Page } from "@/components/admin/useAdmin";
import { ApiError, errorText } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateTime, fromLocalInput, money, toLocalInput } from "@/lib/format";
import { useConfirm } from "@/components/ui/useConfirm";

type TicketType = {
  id: number;
  name: string;
  name_en: string;
  description: string;
  description_en: string;
  price: number;
  /** Хямдрахаас өмнөх үнэ. null — хямдралгүй */
  original_price: number | null;
  /** Хугацаатай хямдрал — гурвуулаа null бол тохируулаагүй */
  discount_price: number | null;
  discount_start: string | null;
  discount_end: string | null;
  discount_status: "scheduled" | "active" | "ended" | null;
  /** Нэг тасалбарт тооцох хүний тоо */
  people_per_ticket: number;
  sales_limit: number;
  sales_end: string;
  max_per_order: number;
  /** false бол промо код хэрэглэх боломжгүй */
  allows_promo: boolean;
  is_active: boolean;
  /** reserved/paid/used/gift — тасалбарын ширхэгээр */
  reserved: number;
  paid: number;
  used: number;
  /** paid-д багтсан үнэгүй олгосон тоо */
  gift: number;
  /** Нэвтрэх хүний тоогоор */
  paid_people: number;
  used_people: number;
};

type PromoCode = {
  id: number;
  code: string;
  discount_type: "percent" | "amount";
  discount_value: number;
  /** null — хязгааргүй */
  usage_limit: number | null;
  is_active: boolean;
  note: string;
  created_at: string;
  /** Цуцлагдаагүй захиалгын тоо (= ашигласан удаа) */
  used: number;
  /** Үүнээс төлбөр нь баталгаажсан */
  paid: number;
  /** Баталгаажсан захиалгуудад олгосон нийт хөнгөлөлт (₮) */
  discount_total: number;
};

type Order = {
  id: number;
  payment_code: string;
  ticket_type_name: string;
  quantity: number;
  people: number;
  unit_price: number;
  promo_code: string;
  discount_amount: number;
  amount_due: number;
  paid_amount: number;
  buyer_name: string;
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
  refunded_amount: number;
  refunds: { id: number; amount: number; reason: string; created_at: string; settled: boolean }[];
  is_gift: boolean;
  gift_note: string;
  issued_by: string;
};

type Recipient = { id: number; email: string; phone: string; full_name: string };

export default function TicketsAdminPage() {
  const types = useAdmin<TicketType[]>("/admin/ticket-types/");
  const [editing, setEditing] = useState<TicketType | "new" | null>(null);
  const [gifting, setGifting] = useState(false);
  const [ordersVersion, setOrdersVersion] = useState(0);

  return (
    <>
      <PageHead title="Тасалбар" sub="Тасалбарын төрөл, захиалга болон үүдний шалгалт">
        <button type="button" className="btn btn-ghost" onClick={() => setGifting(true)} disabled={!types.data?.length}>
          🎁 Үнэгүй тасалбар олгох
        </button>
        <button type="button" className="btn btn-primary" onClick={() => setEditing("new")}>
          + Тасалбарын төрөл
        </button>
      </PageHead>

      <CheckIn />

      {gifting && types.data && (
        <GiftForm
          types={types.data}
          onIssued={() => {
            types.reload();
            setOrdersVersion((v) => v + 1);
          }}
          onClose={() => setGifting(false)}
        />
      )}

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
                    {t.people_per_ticket > 1 && <div className={a.muted}>1 тасалбар = {t.people_per_ticket} хүн</div>}
                    {t.description && <div className={a.muted}>{t.description}</div>}
                    {!t.allows_promo && <div className={a.muted}>Промо код хамаарахгүй</div>}
                  </td>
                  <td className={a.num}>
                    {money(t.price)}
                    {t.original_price !== null && (
                      <div className={a.muted}>
                        <s>{money(t.original_price)}</s>
                      </div>
                    )}
                    <Discount type={t} />
                  </td>
                  <td className={a.num}>
                    {t.paid}
                    {t.paid_people !== t.paid && <div className={a.muted}>{t.paid_people} хүн</div>}
                    {t.gift > 0 && <div className={a.muted}>үүнээс 🎁 {t.gift}</div>}
                  </td>
                  <td className={a.num}>
                    {t.reserved} / {t.sales_limit}
                  </td>
                  <td className={a.num}>
                    {t.used}
                    {t.used_people !== t.used && <div className={a.muted}>{t.used_people} хүн</div>}
                  </td>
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

      <PromoCodes />

      <Orders types={types.data ?? []} version={ordersVersion} />
    </>
  );
}

const DISCOUNT_STATUS = { scheduled: "Эхлээгүй", active: "Идэвхтэй", ended: "Дууссан" };

function Discount({ type }: { type: TicketType }) {
  if (!type.discount_status) return null;
  // Багана өргөсөж «Засах» товчийг дэлгэцээс гаргахгүйн тулд оныг хасаж, мөр мөрөөр бичнэ.
  const [start, end] = [type.discount_start, type.discount_end].map((at) => dateTime(at).slice(5));
  return (
    <div className={type.discount_status === "active" ? undefined : a.muted}>
      🏷 {money(type.discount_price)}
      <div>{DISCOUNT_STATUS[type.discount_status]}</div>
      <div className={a.muted}>
        {start} –<br />
        {end}
      </div>
    </div>
  );
}

const promoLabel = (p: Pick<PromoCode, "discount_type" | "discount_value">) =>
  p.discount_type === "percent" ? `−${p.discount_value}%` : `−${money(p.discount_value)} / тасалбар`;

/** Промо код: хөнгөлөлтийн хэмжээ (хувь эсвэл нэг тасалбарт тогтмол дүн), нийт ашиглах тоо. */
function PromoCodes() {
  const { authApi } = useAuth();
  const [ask, confirmDialog] = useConfirm();
  const list = useAdmin<PromoCode[]>("/admin/promo-codes/");
  const [editing, setEditing] = useState<PromoCode | "new" | null>(null);
  const [error, setError] = useState("");

  const toggle = async (p: PromoCode) => {
    setError("");
    try {
      await authApi(`/admin/promo-codes/${p.id}/`, { method: "PATCH", body: JSON.stringify({ is_active: !p.is_active }) });
      list.reload();
    } catch (e) {
      setError(apiMessage(e));
    }
  };

  const remove = async (p: PromoCode) => {
    if (!(await ask({ title: "Промо код устгах уу?", message: `${p.code} устгагдана.`, confirmLabel: "Устгах" }))) return;
    setError("");
    try {
      await authApi(`/admin/promo-codes/${p.id}/`, { method: "DELETE" });
      list.reload();
    } catch (e) {
      setError(apiMessage(e));
    }
  };

  return (
    <section className={a.section}>
      {confirmDialog}
      <div className={a.toolbar}>
        <h2 style={{ margin: 0, flex: 1 }}>Промо код</h2>
        <button type="button" className={`btn btn-ghost ${a.small}`} onClick={() => setEditing("new")}>
          + Промо код
        </button>
      </div>
      {editing && (
        <PromoForm
          initial={editing === "new" ? null : editing}
          onDone={() => {
            setEditing(null);
            list.reload();
          }}
          onCancel={() => setEditing(null)}
        />
      )}
      {error && <p className={a.error}>{error}</p>}
      <div className={a.tableWrap}>
        <table className={a.table}>
          <thead>
            <tr>
              <th>Код</th>
              <th>Хөнгөлөлт</th>
              <th className={a.num}>Ашигласан / Хязгаар</th>
              <th className={a.num}>Төлсөн</th>
              <th className={a.num}>Нийт хөнгөлсөн</th>
              <th>Төлөв</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {list.data?.map((p) => {
              const exhausted = p.usage_limit !== null && p.used >= p.usage_limit;
              return (
                <tr key={p.id}>
                  <td>
                    <strong className={a.mono}>{p.code}</strong>
                    {p.note && <div className={a.muted}>{p.note}</div>}
                  </td>
                  <td className={a.nowrap}>{promoLabel(p)}</td>
                  <td className={a.num}>
                    {p.used} / {p.usage_limit ?? "∞"}
                  </td>
                  <td className={a.num}>{p.paid}</td>
                  <td className={a.num}>{money(p.discount_total)}</td>
                  <td>
                    <Badge
                      status={!p.is_active ? "cancelled" : exhausted ? "pending" : "paid"}
                      label={!p.is_active ? "Идэвхгүй" : exhausted ? "Дууссан" : "Идэвхтэй"}
                    />
                  </td>
                  <td>
                    <div className={a.actions}>
                      <button type="button" className={`btn btn-ghost ${a.small}`} onClick={() => setEditing(p)}>
                        Засах
                      </button>
                      <button type="button" className={`btn btn-ghost ${a.small}`} onClick={() => toggle(p)}>
                        {p.is_active ? "Зогсоох" : "Идэвхжүүлэх"}
                      </button>
                      {p.used === 0 && p.paid === 0 && (
                        <button type="button" className={`btn btn-ghost ${a.small}`} onClick={() => remove(p)}>
                          Устгах
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {list.data?.length === 0 && <Empty>Промо код үүсгээгүй байна.</Empty>}
      </div>
    </section>
  );
}

function PromoForm({ initial, onDone, onCancel }: { initial: PromoCode | null; onDone: () => void; onCancel: () => void }) {
  const { authApi } = useAuth();
  const [form, setForm] = useState({
    code: initial?.code ?? "",
    discount_type: initial?.discount_type ?? "percent",
    discount_value: String(initial?.discount_value ?? ""),
    usage_limit: initial?.usage_limit == null ? "" : String(initial.usage_limit),
    note: initial?.note ?? "",
    is_active: initial?.is_active ?? true,
  });
  const [error, setError] = useState("");
  const percent = form.discount_type === "percent";
  // Ашиглагдсан кодын нэрийг backend солихыг зөвшөөрөхгүй.
  const codeLocked = !!initial && initial.used + initial.paid > 0;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    const body = {
      ...form,
      discount_value: Number(form.discount_value),
      usage_limit: form.usage_limit.trim() === "" ? null : Number(form.usage_limit),
    };
    try {
      await authApi(initial ? `/admin/promo-codes/${initial.id}/` : "/admin/promo-codes/", {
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
        {initial ? `«${initial.code}» засах` : "Шинэ промо код"}
      </h2>
      <div className={a.form}>
        <label>
          Код
          <input
            className={`${a.input} ${a.mono}`}
            value={form.code}
            onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase() })}
            pattern="[A-Za-z0-9_\-]{3,30}"
            maxLength={30}
            placeholder="SNOW20"
            disabled={codeLocked}
            required
          />
          <span className={a.hint}>
            {codeLocked ? "Ашиглагдсан кодын нэрийг солихгүй." : "3-30 тэмдэгт: латин үсэг, тоо, - эсвэл _"}
          </span>
        </label>
        <label>
          Хөнгөлөлтийн төрөл
          <select
            className={a.select}
            value={form.discount_type}
            onChange={(e) => setForm({ ...form, discount_type: e.target.value as PromoCode["discount_type"] })}
          >
            <option value="percent">Хувиар (%)</option>
            <option value="amount">Тогтмол дүнгээр (нэг тасалбарт, ₮)</option>
          </select>
        </label>
        <label>
          {percent ? "Хөнгөлөх хувь (%)" : "Нэг тасалбараас хасах дүн (₮)"}
          <input
            className={a.input}
            type="number"
            min={1}
            max={percent ? 100 : undefined}
            value={form.discount_value}
            onChange={(e) => setForm({ ...form, discount_value: e.target.value })}
            required
          />
          <span className={a.hint}>
            {percent ? "100% бол тасалбар үнэгүй болж шууд баталгаажна." : "Тасалбарын үнээс их бол тасалбар үнэгүй болно."}
          </span>
        </label>
        <label>
          Нийт ашиглах тоо
          <input
            className={a.input}
            type="number"
            min={1}
            value={form.usage_limit}
            onChange={(e) => setForm({ ...form, usage_limit: e.target.value })}
            placeholder="Хязгааргүй"
          />
          <span className={a.hint}>Нэг захиалга = нэг удаа. Цуцлагдсан захиалга тоологдохгүй. Хоосон бол хязгааргүй.</span>
        </label>
        <label className={a.check}>
          <input type="checkbox" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />
          Идэвхтэй
        </label>
        <label className={a.wide}>
          Тайлбар (зөвхөн админд)
          <input
            className={a.input}
            value={form.note}
            maxLength={200}
            onChange={(e) => setForm({ ...form, note: e.target.value })}
            placeholder="Instagram giveaway, ивээн тэтгэгчийн ажилчид..."
          />
        </label>
        {initial && (
          <p className={`${a.muted} ${a.wide}`} style={{ fontSize: "0.82rem" }}>
            Хөнгөлөлтийн хэмжээг өөрчилбөл зөвхөн шинэ захиалгад нөлөөлнө. Өмнөх захиалгын дүн хэвээр үлдэнэ.
          </p>
        )}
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

function TypeForm({ initial, onDone, onCancel }: { initial: TicketType | null; onDone: () => void; onCancel: () => void }) {
  const { authApi } = useAuth();
  const [form, setForm] = useState({
    name: initial?.name ?? "",
    description: initial?.description ?? "",
    name_en: initial?.name_en ?? "",
    description_en: initial?.description_en ?? "",
    price: String(initial?.price ?? ""),
    original_price: String(initial?.original_price ?? ""),
    discount_price: String(initial?.discount_price ?? ""),
    discount_start: toLocalInput(initial?.discount_start),
    discount_end: toLocalInput(initial?.discount_end),
    sales_limit: String(initial?.sales_limit ?? ""),
    sales_end: toLocalInput(initial?.sales_end) || "2027-01-17T12:00",
    max_per_order: String(initial?.max_per_order ?? 10),
    people_per_ticket: String(initial?.people_per_ticket ?? 1),
    allows_promo: initial?.allows_promo ?? true,
    is_active: initial?.is_active ?? true,
  });
  const [error, setError] = useState("");
  const hasDiscount = form.discount_price.trim() !== "";
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setForm({ ...form, [k]: e.target.value });

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    const body = {
      ...form,
      price: Number(form.price),
      original_price: form.original_price.trim() === "" ? null : Number(form.original_price),
      discount_price: hasDiscount ? Number(form.discount_price) : null,
      discount_start: hasDiscount ? fromLocalInput(form.discount_start) : null,
      discount_end: hasDiscount ? fromLocalInput(form.discount_end) : null,
      sales_limit: Number(form.sales_limit),
      max_per_order: Number(form.max_per_order),
      people_per_ticket: Number(form.people_per_ticket),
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
          Хямдрахаас өмнөх үнэ (₮)
          <input
            className={a.input}
            type="number"
            min={1}
            value={form.original_price}
            onChange={set("original_price")}
            placeholder="Хямдралгүй"
          />
          <span className={a.hint}>Сайтад дундуур нь зурж, хямдралын хувийг харуулна. Төлөх үнэ нь дээрх «Үнэ».</span>
        </label>
        <label>
          Нэг тасалбарт тооцох хүний тоо
          <input
            className={a.input}
            type="number"
            min={1}
            max={20}
            value={form.people_per_ticket}
            onChange={set("people_per_ticket")}
            required
          />
          <span className={a.hint}>Ж: гэр бүлийн тасалбар = 4. Нэг QR-ээр энэ тооны хүн нэвтэрнэ.</span>
        </label>
        <label>
          Борлуулах хязгаар (тасалбарын ширхэг)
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
        <div className={`${a.form} ${a.wide}`}>
          <label>
            Хугацаатай хямдралын үнэ (₮)
            <input
              className={a.input}
              type="number"
              min={1}
              value={form.discount_price}
              onChange={set("discount_price")}
              placeholder="Хямдралгүй"
            />
            <span className={a.hint}>
              Заасан хугацаанд энэ үнээр зарж, дуусмагц «Үнэ» рүү өөрөө буцна. Промо код зөвшөөрсөн бол энэ үнээс нэмж хасна.
            </span>
          </label>
          <label>
            Хямдрал эхлэх
            <input
              className={a.input}
              type="datetime-local"
              value={form.discount_start}
              onChange={set("discount_start")}
              disabled={!hasDiscount}
              required
            />
          </label>
          <label>
            Хямдрал дуусах
            <input
              className={a.input}
              type="datetime-local"
              value={form.discount_end}
              min={form.discount_start}
              onChange={set("discount_end")}
              disabled={!hasDiscount}
              required
            />
          </label>
        </div>
        <label className={a.check}>
          <input type="checkbox" checked={form.allows_promo} onChange={(e) => setForm({ ...form, allows_promo: e.target.checked })} />
          Промо код хэрэглэж болно
        </label>
        <label className={a.check}>
          <input type="checkbox" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />
          Идэвхтэй
        </label>
        <label className={a.wide}>
          Тайлбар
          <input className={a.input} value={form.description} onChange={set("description")} />
        </label>
        <label>
          Тасалбарын нэр (англи) <span className={a.hint}>(хоосон бол монголоороо харагдана)</span>
          <input className={a.input} value={form.name_en} onChange={set("name_en")} placeholder={form.name} />
        </label>
        <label>
          Тайлбар (англи)
          <input className={a.input} value={form.description_en} onChange={set("description_en")} placeholder={form.description} />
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

/** Бүртгэлтэй хэрэглэгчид үнэгүй тасалбар олгох: тасалбар нь «Миний тасалбар»-т нэмэгдэж, QR имэйлээр очно. */
function GiftForm({ types, onIssued, onClose }: { types: TicketType[]; onIssued: () => void; onClose: () => void }) {
  const { authApi } = useAuth();
  const [ask, confirmDialog] = useConfirm();
  const [form, setForm] = useState({ ticket_type: String(types[0]?.id ?? ""), quantity: "1", user: "", note: "" });
  const [recipient, setRecipient] = useState<Recipient | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");

  const message = (e: unknown) =>
    e instanceof ApiError
      ? Object.values(e.errors).map((v) => errorText(v)).filter(Boolean).join(" · ") || "Алдаа гарлаа."
      : "Алдаа гарлаа.";

  const lookup = async () => {
    setError("");
    setDone("");
    setRecipient(null);
    if (!form.user.trim()) return;
    try {
      setRecipient(await authApi<Recipient>(`/admin/orders/gift-recipient/${qs({ q: form.user.trim() })}`));
    } catch (e) {
      setError(message(e));
    }
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!recipient) return;
    const type = types.find((t) => String(t.id) === form.ticket_type);
    const who = recipient.full_name || recipient.email;
    if (!(await ask({ title: "Үнэгүй тасалбар олгох уу?", message: `${who}-д «${type?.name}» ${form.quantity} тасалбар (${Number(form.quantity) * (type?.people_per_ticket ?? 1)} хүн).`, confirmLabel: "Олгох" }))) return;
    setBusy(true);
    setError("");
    try {
      const o = await authApi<Order>("/admin/orders/gift/", {
        method: "POST",
        body: JSON.stringify({ ticket_type: Number(form.ticket_type), quantity: Number(form.quantity), user: recipient.email, note: form.note }),
      });
      setDone(`✓ ${who}-д олголоо. Тасалбар ${o.ticket?.number ?? ""} — «Миний тасалбар»-т нэмэгдэж, ${o.email} хаяг руу QR илгээгдэнэ.`);
      setForm({ ...form, quantity: "1", user: "", note: "" });
      setRecipient(null);
      onIssued();
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className={`${a.card} ${a.section}`} onSubmit={submit}>
      {confirmDialog}
      <h2 className={a.statLabel} style={{ marginBottom: 6 }}>
        🎁 Үнэгүй тасалбар олгох
      </h2>
      <p className={a.muted} style={{ fontSize: "0.85rem", marginBottom: 12 }}>
        Зөвхөн сайтад бүртгэлтэй хэрэглэгчид олгоно. Тасалбар нь хэрэглэгчийн «Миний тасалбар» хэсэгт нэмэгдэж, QR код
        бүртгэлийн имэйл рүү нь очно. Төрлийн хязгаарт тооцогдоно.
      </p>
      <div className={a.form}>
        <label className={a.wide}>
          Хэрэглэгчийн имэйл эсвэл утас
          <div className={a.toolbar} style={{ marginBottom: 0 }}>
            <input
              className={a.input}
              value={form.user}
              onChange={(e) => {
                setForm({ ...form, user: e.target.value });
                setRecipient(null);
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  void lookup();
                }
              }}
              placeholder="name@gmail.com эсвэл 99112233"
              style={{ flex: "1 1 240px" }}
            />
            <button type="button" className={`btn btn-ghost ${a.small}`} onClick={lookup} disabled={!form.user.trim()}>
              Шалгах
            </button>
          </div>
          {recipient && (
            <span className={a.ok}>
              ✓ {recipient.full_name ? `${recipient.full_name} · ` : ""}
              {recipient.email} · {recipient.phone}
            </span>
          )}
        </label>
        <label>
          Тасалбарын төрөл
          <select className={a.select} value={form.ticket_type} onChange={(e) => setForm({ ...form, ticket_type: e.target.value })}>
            {types.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name} (үлдсэн {Math.max(t.sales_limit - t.reserved, 0)})
              </option>
            ))}
          </select>
        </label>
        <label>
          Тасалбарын тоо
          <input className={a.input} type="number" min={1} max={20} value={form.quantity} onChange={(e) => setForm({ ...form, quantity: e.target.value })} required />
        </label>
        <label className={a.wide}>
          Тайлбар (хэнд, яагаад — зөвхөн админд харагдана)
          <input className={a.input} value={form.note} maxLength={200} onChange={(e) => setForm({ ...form, note: e.target.value })} placeholder="Ивээн тэтгэгч, шүүгч, хөтлөгч..." />
        </label>
        <div className={`${a.actions} ${a.wide}`}>
          <button type="submit" className="btn btn-primary" disabled={!recipient || busy}>
            {busy ? "Олгож байна..." : "Олгох"}
          </button>
          <button type="button" className="btn btn-ghost" onClick={onClose}>
            Хаах
          </button>
          {error && <span className={a.error}>{error}</span>}
          {done && <span className={a.ok}>{done}</span>}
        </div>
      </div>
    </form>
  );
}

function Orders({ types, version }: { types: TicketType[]; version: number }) {
  const { authApi } = useAuth();
  const [ask, confirmDialog] = useConfirm();
  const [filters, setFilters] = useState({ status: "", ticket_type: "", q: "" });
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState<number | null>(null);
  const [error, setError] = useState("");
  // status="gift" нь API-д gift=1 шүүлтүүр болно.
  const { status: statusFilter, ...rest } = filters;
  const list = useAdmin<Page<Order>>(
    `/admin/orders/${qs({ ...rest, ...(statusFilter === "gift" ? { gift: 1 } : { status: statusFilter }), page })}`,
  );
  const { reload } = list;
  useEffect(() => {
    if (version) reload();
  }, [version, reload]);

  const setFilter = (k: keyof typeof filters, v: string) => {
    setFilters({ ...filters, [k]: v });
    setPage(1);
  };

  const act = async (o: Order, action: "cancel" | "resend-email") => {
    if (action === "cancel" && !(await ask({ title: "Захиалга цуцлах уу?", message: `${o.payment_code} захиалга цуцлагдана.`, confirmLabel: "Цуцлах" }))) return;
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
      {confirmDialog}
      <h2>Захиалгууд</h2>
      <div className={a.toolbar}>
        <input
          className={a.input}
          type="search"
          placeholder="6 оронтой код, тасалбарын дугаар, нэр, утас, имэйл..."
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
          <option value="gift">🎁 Үнэгүй олгосон</option>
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
                  <td className={a.mono}>
                    {o.payment_code}
                    {o.is_gift && <div className={a.muted}>🎁 Үнэгүй</div>}
                  </td>
                  <td>{o.ticket_type_name}</td>
                  <td className={a.num}>
                    {o.quantity}
                    {o.people !== o.quantity && <div className={a.muted}>{o.people} хүн</div>}
                  </td>
                  <td className={a.num}>
                    {money(o.paid_amount)} / {money(o.amount_due)}
                    {o.promo_code && (
                      <div className={a.muted}>
                        🏷 {o.promo_code} −{money(o.discount_amount)}
                      </div>
                    )}
                  </td>
                  <td>
                    {o.buyer_name && <div>{o.buyer_name}</div>}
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
                              {dateTime(o.expires_at)} — дараа нь захиалга цуцлагдана.
                            </p>
                          )}
                        </div>
                        <div>
                          <h3>Төлбөр</h3>
                          {o.is_gift ? (
                            <p className={a.muted}>Төлбөргүй — үнэгүй олгосон тасалбар.</p>
                          ) : o.payments.length === 0 ? (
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
                          {o.refunds.length > 0 && (
                            <ul className={a.list} style={{ marginTop: 6 }}>
                              {o.refunds.map((rf) => (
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
                            Хэрэглэгч: {o.user_email || "Бүртгэлгүй (нэвтрэхгүйгээр захиалсан)"}
                            {o.is_gift && (
                              <>
                                <br />
                                🎁 Үнэгүй олгосон{o.issued_by ? `: ${o.issued_by}` : ""}
                                {o.gift_note && ` — ${o.gift_note}`}
                              </>
                            )}
                          </p>
                        </div>
                        <div>
                          <h3>Үйлдэл</h3>
                          <div className={a.actions}>
                            {(o.status === "pending" || (o.is_gift && o.status === "paid" && o.ticket?.status !== "used")) && (
                              <button type="button" className={`btn btn-ghost ${a.small}`} onClick={() => act(o, "cancel")}>
                                Цуцлах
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
