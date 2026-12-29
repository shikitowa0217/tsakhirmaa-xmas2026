import { API_URL, type EventRaw } from "./event";

export type ApiErrors = Record<string, unknown>;

export class ApiError extends Error {
  constructor(public status: number, public errors: ApiErrors) {
    super(`API ${status}`);
  }
}

/** Алдаатай хариуг ApiError болгож шиднэ. FormData үед Content-Type-г browser өөрөө тавина. */
export async function request(path: string, init?: RequestInit): Promise<Response> {
  const isForm = typeof FormData !== "undefined" && init?.body instanceof FormData;
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: {
        ...(isForm ? {} : { "Content-Type": "application/json" }),
        Accept: "application/json",
        ...init?.headers,
      },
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

export type UploadProgress = { loaded: number; total: number };

/** Файлыг явцтай нь илгээнэ. fetch илгээлтийн явцыг мэдээлдэггүй тул XMLHttpRequest ашиглана. */
export function upload<T>(
  path: string,
  body: FormData,
  accessToken: string,
  onProgress: (p: UploadProgress) => void,
): Promise<T> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_URL}${path}`);
    xhr.setRequestHeader("Accept", "application/json");
    xhr.setRequestHeader("Authorization", `Bearer ${accessToken}`);
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress({ loaded: e.loaded, total: e.total });
    };
    xhr.onerror = () =>
      reject(new ApiError(0, { detail: "Сервертэй холбогдож чадсангүй. Интернэт холболтоо шалгана уу." }));
    xhr.onload = () => {
      let data: unknown = null;
      try {
        data = JSON.parse(xhr.responseText);
      } catch {
        /* nginx-ийн алдаа (413, 502 г.м.) HTML байдаг */
      }
      if (xhr.status >= 200 && xhr.status < 300) resolve(data as T);
      else reject(new ApiError(xhr.status, (data as ApiErrors) ?? { detail: "Алдаа гарлаа. Дахин оролдоно уу." }));
    };
    xhr.send(body);
  });
}

/** DRF-ийн алдааны утгыг (string | string[]) нэг мөр текст болгоно. */
export function errorText(value: unknown): string | undefined {
  if (!value) return undefined;
  if (typeof value === "string") return value;
  if (Array.isArray(value) && value.every((v) => typeof v === "string")) return value.join(" ");
  return undefined;
}

/** Тэмцээний материалын нэг файлын хэсэг (backend apps/contest/materials.py). */
export type FileType = "audio" | "video" | "document" | "image";
export type MaterialSlot = {
  key: string;
  label: string;
  label_en?: string;
  types: FileType[];
  max_mb: number;
  extensions: string[];
  /** <input accept>-д бэлэн: ".mp3,.wav,..." */
  accept: string;
};
/** Илгээсэн файл */
export type MaterialFile = { key: string; label: string; label_en?: string; name: string; uploaded_at: string };

export type ContestPrize = { place: number; amount: number; extras: string[] };

/** Шүүлтийн нэг шалгуур. Оноо 0 бол сайтад оноо харагдахгүй. */
export type CriterionItem = { name: string; description: string; points: number };
/** Шалгуурын бүлэг (ж: А. Хувцас). Бүлгийн оноо = мөрүүдийн нийлбэр. */
export type CriteriaGroup = { title: string; items: CriterionItem[] };

/** Тэмцээний удирдамжийн засагдах агуулга (backend apps/contest/rules.py). Текстэд **тод** бичиж болно. */
export type ContestRules = {
  lead: string;
  audience: string;
  format_title: string;
  format_sub: string;
  requirements: string[];
  criteria: CriteriaGroup[];
  scoring_note: string;
  prizes: ContestPrize[];
  prize_note: string;
  organizer: string;
};

export type Contest = {
  slug: string;
  name: string;
  name_en: string;
  rules: ContestRules;
  /** Хоосон хэсэг нь монголоороо харагдана */
  rules_en: ContestRules;
  material_slots: MaterialSlot[];
  form_type: string;
  /** Сайтаар бүртгэл авдаг эсэх — зөвхөн косплей тэмцээн */
  has_registration: boolean;
  /** Нэг гишүүний оролцогчийн хураамж */
  fee: number;
  registration_deadline: string | null;
  materials_deadline: string | null;
  max_teams: number | null;
  is_full: boolean;
  is_accepting: boolean;
};

export type BankInfo = {
  bank: string;
  account_number: string;
  account_holder: string;
  iban: string;
};

export type RegistrationMember = {
  name: string;
  character: string;
  fandom: string;
};

export type MaterialsInfo = {
  status: "none" | "submitted" | "approved" | "rejected";
  status_label: string;
  note: string;
  deadline: string | null;
  submitted_at: string | null;
  /** Байршуулах хэсгүүд (тэмцээний тохиргоо) */
  slots: MaterialSlot[];
  /** Илгээсэн файлууд (хэсэг тус бүрт нэг) */
  files: MaterialFile[];
};

export type ContestRegistration = {
  id: number;
  contest: string;
  contest_en: string;
  contest_slug: string;
  team_name: string;
  contact_email: string;
  contact_phone: string;
  member_count: number;
  members: RegistrationMember[];
  performance_label: string;
  payment_code: string;
  fee_per_member: number;
  amount_due: number;
  paid_amount: number;
  remaining_amount: number;
  /** Орсон төлбөрөөр хэдэн гишүүний хураамж хаагдсан */
  covered_members: number;
  status: "pending" | "paid" | "cancelled";
  status_label: string;
  bank: BankInfo;
  materials: MaterialsInfo;
  created_at: string;
  /** Багийн гишүүдэд хуваалцах холбоосын токен (зөвхөн эзэмшигчид) */
  share_token: string;
  /** Бүртгэлийн хугацаанд оролцогч мэдээллээ засаж болох эсэх */
  can_edit: boolean;
};

/** Хуваалцах холбоосоор (нэвтрэхгүйгээр) харах бүртгэл — холбоо барих мэдээлэл, файлын нэргүй. */
export type SharedRegistration = Omit<ContestRegistration, "id" | "contact_email" | "contact_phone" | "share_token" | "can_edit" | "materials"> & {
  materials: Pick<MaterialsInfo, "status" | "status_label" | "deadline">;
};

export type TicketType = {
  id: number;
  name: string;
  name_en: string;
  description: string;
  description_en: string;
  /** Одоо төлөх үнэ — хугацаатай хямдрал үйлчилж байвал хямдарсан нь */
  price: number;
  /** Хямдрахаас өмнөх үнэ (дундуур нь зурж харуулна). null — хямдралгүй */
  original_price: number | null;
  /** Одоо үйлчилж байгаа хугацаатай хямдрал дуусах мөч. null — хугацаатай хямдрал алга */
  discount_end: string | null;
  /** Нэг тасалбарт тооцох хүний тоо (ж: гэр бүлийн тасалбар = 4) */
  people_per_ticket: number;
  sales_end: string;
  max_per_order: number;
  sold_out: boolean;
  is_on_sale: boolean;
  /** false бол энэ тасалбарт промо код хэрэглэх боломжгүй */
  allows_promo: boolean;
};

export type ProgramItem = {
  id: number;
  start_time: string;
  end_time: string | null;
  title: string;
  description: string;
  stage: string;
  title_en: string;
  description_en: string;
  stage_en: string;
};

export type FaqItem = { id: number; question: string; answer: string; question_en: string; answer_en: string };

export type EventData = EventRaw & {
  program: ProgramItem[];
  ticket_types: TicketType[];
  contests: Contest[];
  faq: FaqItem[];
  /** qpay: QPay идэвхтэй эсэх — нэвтрэхгүйгээр захиалахад шаардлагатай */
  payment: BankInfo & { qpay: boolean };
};

export type PaymentMethod = "qpay" | "bank";

export type TicketOrder = {
  payment_code: string;
  ticket_type_name: string;
  ticket_type_name_en: string;
  /** Тасалбарын ширхэг */
  quantity: number;
  /** Нэвтрэх хүний тоо (ширхэг × нэг тасалбарт тооцох хүн) */
  people: number;
  unit_price: number;
  /** Хямдрахаас өмнөх нэгж үнэ. null — хямдралгүй */
  original_price: number | null;
  /** false бол энэ тасалбарт промо код хэрэглэх боломжгүй */
  allows_promo: boolean;
  /** Хэрэглэсэн промо код ("" — хэрэглээгүй) */
  promo_code: string;
  /** Промо кодын нийт хөнгөлөлт (₮); amount_due = unit_price × quantity − discount_amount */
  discount_amount: number;
  amount_due: number;
  /** Зочин холбоо барих мэдээллээ «Төлбөр төлөх» дарахад оруулна — тэр хүртэл хоосон */
  full_name: string;
  phone: string;
  email: string;
  /** "" — «Төлбөр төлөх» товч дараагүй */
  payment_method: PaymentMethod | "";
  status: "pending" | "paid" | "cancelled";
  status_label: string;
  /** Төлбөр баталгаажсаны дараа үүснэ: 8 оронтой дугаар, хүний тоо, шифрлэгдсэн QR токен */
  ticket: {
    number: string;
    quantity: number;
    status: "active" | "used" | "cancelled";
    status_label: string;
    used_at: string | null;
    qr: string;
  } | null;
  expires_at: string;
  /** Хариу ирэх мөчид төлөхөд үлдсэн секунд */
  expires_in: number;
  /** Төлөх хугацаа дуусч автоматаар цуцлагдсан — хугацаандаа төлсөн нь хуулгаар батлагдвал захиалга өөрөө сэргэнэ */
  expired: boolean;
  paid_at: string | null;
  /** Админы олгосон үнэгүй тасалбар */
  is_gift: boolean;
  /** Хэрэглэгч өөрөө цуцалж болох эсэх (төлбөр хүлээгдэж буй, төлбөр ороогүй) */
  can_cancel: boolean;
  created_at: string;
  /** qpay: энэ захиалгыг QPay-ээр төлөх боломжтой эсэх; qpay_surcharge: QPay-ээр төлөхөд нэмэгдэх дүн (₮) */
  payment: BankInfo & { description: string; amount: number; qpay: boolean; qpay_surcharge: number };
};

/** POST /tickets/guest/orders/ — guest_token-ыг зөвхөн энэ хариунд өгнө, захиалгаа дараа нь түүгээр харна. */
export type NewGuestOrder = TicketOrder & { guest_token: string };

/** POST .../pay/ — QPay-ээр төлөх бол QR-тай хамт. null — дансаар шилжүүлэх, эсвэл 0₮ тул шууд төлөгдсөн */
export type StartedPayment = TicketOrder & { qpay_invoice: QPayInvoice | null };

/** QPay нэхэмжлэх: QR зураг (base64 PNG), банкны аппуудын холбоос */
export type QPayInvoice = {
  /** Төлөх нийт дүн, surcharge орсон */
  amount: string;
  surcharge: string;
  qr_image: string;
  short_url: string;
  bank_links: { name: string; description: string; logo: string; link: string }[];
};
