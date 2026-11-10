"use client";

import QRCode from "qrcode";
import { useEffect, useState } from "react";

/** Серверээс ирсэн шифрлэгдсэн токеныг QR болгон харуулна (үүдэнд уншуулна). */
export default function TicketQr({ value, label, size = 220 }: { value: string; label: string; size?: number }) {
  const [svg, setSvg] = useState("");

  useEffect(() => {
    let alive = true;
    QRCode.toString(value, { type: "svg", margin: 1, errorCorrectionLevel: "M", color: { dark: "#012554", light: "#ffffff" } })
      .then((s) => alive && setSvg(s))
      .catch(() => alive && setSvg(""));
    return () => {
      alive = false;
    };
  }, [value]);

  return (
    <div
      role="img"
      aria-label={`Тасалбарын QR код ${label}`}
      style={{ width: size, height: size, background: "#fff", borderRadius: 12, padding: 8 }}
      // qrcode сангаас үүссэн SVG (хэрэглэгчийн оролт биш)
      dangerouslySetInnerHTML={{ __html: svg }}
    />
  );
}
