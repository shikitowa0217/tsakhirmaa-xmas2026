/** Нэвтрэхгүйгээр хийсэн сүүлийн захиалгын нууц токен: хуудсыг дахин нээхэд төлбөр, QR тасалбар нь үлдэнэ. */
const STORAGE_KEY = "xmas2026.guestOrder";

// localStorage хаалттай (private mode г.м.) үед захиалга хуудас хаагдтал л үлдэнэ.
let memory: string | null = null;

export function readGuestToken(): string | null {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return memory;
  }
}

export function storeGuestToken(token: string | null) {
  memory = token;
  try {
    if (token) localStorage.setItem(STORAGE_KEY, token);
    else localStorage.removeItem(STORAGE_KEY);
  } catch {
    /* ignore */
  }
}
