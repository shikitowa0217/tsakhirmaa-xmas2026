"use client";

import { useEffect, useRef, useState } from "react";
import { useLang } from "@/lib/lang";
import styles from "./ConfirmDialog.module.css";

const CLOSE_MS = 200;

type Props = {
  open: boolean;
  title: string;
  message?: string;
  confirmLabel?: string;
  cancelLabel?: string;
  onConfirm: () => void;
  onCancel: () => void;
};

/** Сайтын загвартай баталгаажуулах цонх (browser-ийн confirm()-ийн оронд). */
export default function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel,
  cancelLabel,
  onConfirm,
  onCancel,
}: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const [closing, setClosing] = useState(false);
  const { t } = useLang();

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);

  const cancel = () => {
    if (closing) return;
    setClosing(true);
    setTimeout(() => {
      setClosing(false);
      onCancel();
    }, CLOSE_MS);
  };

  return (
    <dialog
      ref={ref}
      className={styles.dialog}
      data-closing={closing ? "" : undefined}
      aria-labelledby="confirm-title"
      onCancel={(e) => {
        e.preventDefault();
        cancel();
      }}
      onClick={(e) => e.target === ref.current && cancel()}
    >
      {open && (
        <div className={styles.panel}>
          <h2 id="confirm-title">{title}</h2>
          {message && <p>{message}</p>}
          <div className={styles.actions}>
            <button type="button" className="btn btn-ghost" onClick={cancel}>
              {cancelLabel ?? t("Болих", "Cancel")}
            </button>
            <button type="button" className="btn btn-primary" onClick={onConfirm} autoFocus>
              {confirmLabel ?? t("Тийм", "Yes")}
            </button>
          </div>
        </div>
      )}
    </dialog>
  );
}
