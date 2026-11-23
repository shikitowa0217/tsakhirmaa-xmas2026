"use client";

import { useCallback, useState, type ReactNode } from "react";
import ConfirmDialog from "./ConfirmDialog";

type Options = { title: string; message?: string; confirmLabel?: string; cancelLabel?: string };

/**
 * Browser-ийн confirm()-ийн оронд сайтын загвартай цонх.
 *
 * confirm() зарим browser, апп доторх browser-т (эсвэл «цонх дахин бүү харуул» сонгосон үед) гарахгүй тул
 * ашиглахгүй. `const [ask, confirmDialog] = useConfirm();` — `confirmDialog`-ийг JSX-д байрлуулж,
 * `if (!(await ask({ title: "..." }))) return;` гэж асууна.
 */
export function useConfirm(): [(options: Options) => Promise<boolean>, ReactNode] {
  const [pending, setPending] = useState<{ options: Options; resolve: (ok: boolean) => void } | null>(null);

  const ask = useCallback(
    (options: Options) => new Promise<boolean>((resolve) => setPending({ options, resolve })),
    [],
  );

  const finish = (ok: boolean) => {
    pending?.resolve(ok);
    setPending(null);
  };

  const dialog = (
    <ConfirmDialog
      open={pending !== null}
      title={pending?.options.title ?? ""}
      message={pending?.options.message}
      confirmLabel={pending?.options.confirmLabel}
      cancelLabel={pending?.options.cancelLabel}
      onConfirm={() => finish(true)}
      onCancel={() => finish(false)}
    />
  );

  return [ask, dialog];
}
