/** Backend нь xmas2026-тай нэг (Django) — хэрэглэгч, нэвтрэлт, төлбөр дундаа. */
const API_URL = "/xmas2026/api";

export type ApiErrors = Record<string, unknown>;

export class ApiError extends Error {
  constructor(public status: number, public errors: ApiErrors) {
    super(`API ${status}`);
  }
}

/** Алдаатай хариуг ApiError болгож шиднэ. */
export async function request(path: string, init?: RequestInit): Promise<Response> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", Accept: "application/json", ...init?.headers },
    });
  } catch {
    throw new ApiError(0, { detail: "Сервертэй холбогдож чадсангүй. Интернэт холболтоо шалгана уу." });
  }
  if (!res.ok) {
    const data = await res.json().catch(() => null);
    throw new ApiError(res.status, (data as ApiErrors) ?? { detail: "Алдаа гарлаа. Дахин оролдоно уу." });
  }
  return res;
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await request(path, init);
  return (res.status === 204 ? null : await res.json()) as T;
}

/** DRF-ийн алдааны утгыг (string | string[]) нэг мөр текст болгоно. */
export function errorText(value: unknown): string | undefined {
  if (!value) return undefined;
  if (typeof value === "string") return value;
  if (Array.isArray(value) && value.every((v) => typeof v === "string")) return value.join(" ");
  return undefined;
}

export type Prize = { place: number; amount: number; extras: string[] };
/** Тэмцээний дүрэм — /optcg/admin-аас засна. Хоосон хэсэг сайтад харагдахгүй. */
export type Rules = { lead: string; format_title: string; format_sub: string; requirements: string[]; prizes: Prize[] };

export type Info = {
  name: string;
  name_en: string;
  fee: number;
  registration_deadline: string | null;
  max_players: number | null;
  registered: number;
  is_full: boolean;
  is_accepting: boolean;
  rules: Rules;
  rules_en: Rules;
  /** Зарлаагүй бол null / хоосон */
  date: string | null;
  start_time: string | null;
};

export type Registration = {
  id: number;
  /** Тоглогчийн нэр */
  team_name: string;
  contact_email: string;
  contact_phone: string;
  payment_code: string;
  amount_due: number;
  paid_amount: number;
  remaining_amount: number;
  status: "pending" | "paid" | "cancelled";
  status_label: string;
  bank: { bank: string; account_number: string; account_holder: string; iban: string };
  can_edit: boolean;
  /** Үлдэгдлийг QPay-ээр төлөх боломжтой эсэх */
  qpay: boolean;
};

/** QPay нэхэмжлэх. amount нь surcharge орсон нийт дүн */
export type QPayInvoice = {
  amount: string;
  surcharge: string;
  qr_image: string;
  bank_links: { name: string; description: string; logo: string; link: string }[];
};

export type Settings = {
  fee: number;
  registration_open: boolean;
  registration_deadline: string | null;
  max_teams: number | null;
  rules: Rules;
  rules_en: Rules;
};

export type Player = {
  id: number;
  name: string;
  phone: string;
  email: string;
  payment_code: string;
  status: Registration["status"];
  status_label: string;
  paid_amount: number;
  amount_due: number;
  created_at: string;
};

export type AdminData = { settings: Settings; can_edit: boolean; players: Player[] };
