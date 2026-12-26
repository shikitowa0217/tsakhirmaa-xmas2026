"use client";

import { useState } from "react";
import { useConfirm } from "@/components/ui/useConfirm";
import { ApiError, errorText } from "@/lib/api";
import { useLang } from "@/lib/lang";

/** Төлөгдөөгүй захиалгыг баталгаажуулалт асуугаад цуцална. `dialog`-ийг хуудсандаа заавал зурна. */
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

  const cancel = async () => {
    if (!(await ask({
      title: tr("Захиалга цуцлах уу?", "Cancel this order?"),
      message: tr(`${code} захиалга цуцлагдана.`, `Order ${code} will be cancelled.`),
      confirmLabel: tr("Цуцлах", "Cancel order"),
      cancelLabel: tr("Болих", "Keep it"),
    }))) return;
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

  return { cancel, busy, error, dialog };
}
