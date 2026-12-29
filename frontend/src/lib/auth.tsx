"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import ConfirmDialog from "@/components/ui/ConfirmDialog";
import { api, ApiError, request, upload, type UploadProgress } from "./api";
import { useLang } from "./lang";

export type User = {
  id: number;
  email: string;
  phone: string;
  full_name: string;
  is_staff: boolean;
  /** Тэмцээний бүртгэлийн самбарт (/desk) хандах эрх */
  is_contest_manager: boolean;
  /** QR уншигч апп-д нэвтрэх үүдний ажилтан */
  is_gate_staff: boolean;
};
type Tokens = { access: string; refresh: string };
type AuthResponse = Tokens & { user: User };
export type AuthMode = "login" | "register" | "reset";

export type RegisterInput = { full_name: string; email: string; phone: string; password: string };
export type ResetChannel = "email" | "sms";
export type ResetRequest = { channel: ResetChannel; expires_in: number; resend_in: number };
/** Бүртгэлийн 1-р алхмын хариу: имэйл рүү код илгээгдсэн. */
export type RegisterStart = { token: string; email: string; phone: string; expires_in: number; resend_in: number };

type AuthContextValue = {
  user: User | null;
  ready: boolean;
  modal: AuthMode | null;
  openAuth: (mode?: AuthMode) => void;
  closeAuth: () => void;
  login: (identifier: string, password: string) => Promise<void>;
  /** Бүртгэл 1: мэдээллийг (утас давхцаагүй эсэх г.м.) шалгаад имэйл рүү 6 оронтой код илгээнэ. */
  startRegister: (input: RegisterInput) => Promise<RegisterStart>;
  resendRegisterCode: (token: string) => Promise<{ resend_in: number }>;
  /** Бүртгэл 2: имэйлийн код зөв бол бүртгэл үүсч нэвтэрнэ. */
  verifyRegister: (token: string, emailCode: string) => Promise<void>;
  /** Имэйл эсвэл утас руу нууц үг сэргээх 6 оронтой код илгээнэ. */
  requestPasswordReset: (identifier: string) => Promise<ResetRequest>;
  /** Код зөв бол шинэ нууц үгийг тавьж нэвтэрнэ (бусад төхөөрөмж дээрх нэвтрэлт хүчингүй болно). */
  confirmPasswordReset: (identifier: string, code: string, password: string) => Promise<void>;
  /** Баталгаажуулалт асууж, зөвшөөрвөл гараад хуудсыг refresh хийнэ. */
  logout: () => void;
  authApi: <T>(path: string, init?: RequestInit) => Promise<T>;
  authFetch: (path: string, init?: RequestInit) => Promise<Response>;
  /** Том файл явцтай илгээх. */
  authUpload: <T>(path: string, body: FormData, onProgress: (p: UploadProgress) => void) => Promise<T>;
};

const STORAGE_KEY = "xmas2026.auth";
const AuthContext = createContext<AuthContextValue | null>(null);

// localStorage хаалттай (private mode г.м.) үед ч сайт ажиллана.
function loadTokens(): Tokens | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as Tokens) : null;
  } catch {
    return null;
  }
}

function saveTokens(tokens: Tokens | null) {
  try {
    if (tokens) localStorage.setItem(STORAGE_KEY, JSON.stringify(tokens));
    else localStorage.removeItem(STORAGE_KEY);
  } catch {
    /* ignore */
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const { t } = useLang();
  const [user, setUser] = useState<User | null>(null);
  const [tokens, setTokens] = useState<Tokens | null>(null);
  const [ready, setReady] = useState(false);
  const [modal, setModal] = useState<AuthMode | null>(null);
  const [confirmLogout, setConfirmLogout] = useState(false);

  const setSession = useCallback((t: Tokens | null, u: User | null) => {
    saveTokens(t);
    setTokens(t);
    setUser(u);
  }, []);

  const refreshAccess = useCallback(async (current: Tokens): Promise<string> => {
    const { access } = await api<{ access: string }>("/auth/refresh/", {
      method: "POST",
      body: JSON.stringify({ refresh: current.refresh }),
    });
    const next = { ...current, access };
    saveTokens(next);
    setTokens(next);
    return access;
  }, []);

  /** Access token хугацаа дууссан бол refresh хийгээд нэг удаа дахин оролдоно. */
  const authFetch = useCallback(
    async (path: string, init?: RequestInit, current: Tokens | null = tokens): Promise<Response> => {
      if (!current) throw new ApiError(401, { detail: "Нэвтэрнэ үү." });
      const withToken = (access: string) =>
        request(path, { ...init, headers: { ...init?.headers, Authorization: `Bearer ${access}` } });
      try {
        return await withToken(current.access);
      } catch (e) {
        if (!(e instanceof ApiError) || e.status !== 401) throw e;
        try {
          return await withToken(await refreshAccess(current));
        } catch {
          setSession(null, null);
          throw new ApiError(401, { detail: "Нэвтрэх хугацаа дууссан. Дахин нэвтэрнэ үү." });
        }
      }
    },
    [tokens, setSession, refreshAccess],
  );

  /**
   * Сервер token-ийг файл бүрэн очсоны дараа шалгадаг. Том файл илгээх зуур token дуусаж, бүгдийг дахин илгээхээс
   * сэргийлж эхлэхийн өмнө token-оо шинэчилнэ.
   */
  const authUpload = useCallback(
    async <T,>(path: string, body: FormData, onProgress: (p: UploadProgress) => void): Promise<T> => {
      if (!tokens) throw new ApiError(401, { detail: "Нэвтэрнэ үү." });
      let access: string;
      try {
        access = await refreshAccess(tokens);
      } catch (e) {
        if (!(e instanceof ApiError) || e.status !== 401) throw e;
        setSession(null, null);
        throw new ApiError(401, { detail: "Нэвтрэх хугацаа дууссан. Дахин нэвтэрнэ үү." });
      }
      try {
        return await upload<T>(path, body, access, onProgress);
      } catch (e) {
        if (e instanceof ApiError && e.status === 401)
          throw new ApiError(401, { detail: "Файл илгээхэд хэт удсан тул хүлээж авсангүй. Илүү хурдан интернэтээр дахин оролдоно уу." });
        throw e;
      }
    },
    [tokens, setSession, refreshAccess],
  );

  const authApi = useCallback(
    async <T,>(path: string, init?: RequestInit, current?: Tokens | null): Promise<T> => {
      const res = await authFetch(path, init, current === undefined ? tokens : current);
      return (res.status === 204 ? null : await res.json()) as T;
    },
    [authFetch, tokens],
  );

  useEffect(() => {
    // localStorage зөвхөн browser дээр байдаг тул mount болсны дараа сэргээнэ.
    const restore = async () => {
      const stored = loadTokens();
      if (stored) {
        setTokens(stored);
        try {
          setUser(await authApi<User>("/auth/me/", undefined, stored));
        } catch {
          setSession(null, null);
        }
      }
      setReady(true);
    };
    void restore();
    // Зөвхөн эхний ачаалалт дээр.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const login = useCallback(
    async (identifier: string, password: string) => {
      const res = await api<AuthResponse>("/auth/login/", {
        method: "POST",
        body: JSON.stringify({ identifier, password }),
      });
      setSession({ access: res.access, refresh: res.refresh }, res.user);
      setModal(null);
    },
    [setSession],
  );

  const startRegister = useCallback(
    (input: RegisterInput) =>
      api<RegisterStart>("/auth/register/start/", { method: "POST", body: JSON.stringify(input) }),
    [],
  );

  const resendRegisterCode = useCallback(
    (token: string) =>
      api<{ resend_in: number }>("/auth/register/resend/", { method: "POST", body: JSON.stringify({ token }) }),
    [],
  );

  const verifyRegister = useCallback(
    async (token: string, emailCode: string) => {
      const res = await api<AuthResponse>("/auth/register/verify/", {
        method: "POST",
        body: JSON.stringify({ token, email_code: emailCode }),
      });
      setSession({ access: res.access, refresh: res.refresh }, res.user);
      setModal(null);
    },
    [setSession],
  );

  const requestPasswordReset = useCallback(
    (identifier: string) =>
      api<ResetRequest>("/auth/password-reset/request/", { method: "POST", body: JSON.stringify({ identifier }) }),
    [],
  );

  const confirmPasswordReset = useCallback(
    async (identifier: string, code: string, password: string) => {
      const res = await api<AuthResponse>("/auth/password-reset/confirm/", {
        method: "POST",
        body: JSON.stringify({ identifier, code, password }),
      });
      setSession({ access: res.access, refresh: res.refresh }, res.user);
    },
    [setSession],
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      ready,
      modal,
      openAuth: (mode = "login") => setModal(mode),
      closeAuth: () => setModal(null),
      login,
      startRegister,
      resendRegisterCode,
      verifyRegister,
      requestPasswordReset,
      confirmPasswordReset,
      logout: () => setConfirmLogout(true),
      authApi: (path, init) => authApi(path, init),
      authFetch: (path, init) => authFetch(path, init),
      authUpload,
    }),
    [user, ready, modal, login, startRegister, resendRegisterCode, verifyRegister, requestPasswordReset, confirmPasswordReset, authApi, authFetch, authUpload],
  );

  return (
    <AuthContext.Provider value={value}>
      {children}
      <ConfirmDialog
        open={confirmLogout}
        title={t("Системээс гарах уу?", "Log out?")}
        message={t(
          "Дахин нэвтрэхдээ имэйл эсвэл утасны дугаар, нууц үгээ ашиглана.",
          "You will need your email or phone number and your password to log in again.",
        )}
        confirmLabel={t("Гарах", "Log out")}
        onCancel={() => setConfirmLogout(false)}
        onConfirm={() => {
          setSession(null, null);
          window.location.reload();
        }}
      />
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
