"use client";

import { useState } from "react";
import { useConfirm } from "@/components/ui/useConfirm";
import { ApiError, errorText } from "@/lib/api";
import { useLang } from "@/lib/lang";

/**
 * Төлөгдөөгүй захиалгыг цуцлах: `cancel` — баталгаажуулалт асууна, `release` — шууд (төлж эхлээгүй захиалгад).
 * `dialog`-ийг хуудсандаа заавал зурна.
 */
export function useCancelOrder({
  code,
  request,
  onCancelled,
}: {
  code: string;
  request: () => Promise<unknown>;
  onCancelled: () => void;
}) {
  const { t: tr } = useLang();
  const [ask, dialog] = useConfirm();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const release = async () => {
    setBusy(true);
    setError("");
    try {
      await request();
      onCancelled();
    } catch (e) {
      setError((e instanceof ApiError && errorText(e.errors.detail)) || "Алдаа гарлаа.");
    } finally {
      setBusy(false);
    }
  };

  const cancel = async () => {
    const confirmed = await ask({
      title: tr("Захиалга цуцлах уу?", "Cancel this order?"),
      message: tr(
        `${code} захиалга цуцлагдана. Хэрэв та төлбөрөө төлсөн бол бүү цуцлаарай.`,
        `Order ${code} will be cancelled. If you have already paid, please do not cancel it.`,
      ),
      confirmLabel: tr("Цуцлах", "Cancel order"),
      cancelLabel: tr("Болих", "Keep it"),
    });
    if (confirmed) await release();
  };

  return { cancel, release, busy, error, dialog };
}
