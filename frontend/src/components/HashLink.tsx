"use client";

import Link from "next/link";
import type { ComponentProps, MouseEvent } from "react";
import { BASE_PATH } from "@/lib/event";

/**
 * "/#section" холбоос. Landing дээр байхад Next-ийн Link URL-ийг сольдог ч гүйлгэдэггүй тул
 * элемент рүү өөрөө гүйлгэнэ. Өөр хуудсан дээр бол энгийн Link-ээр landing руу шилжинэ.
 */
export default function HashLink({ href, onClick, ...rest }: ComponentProps<typeof Link> & { href: string }) {
  // usePathname()-ийг render үед дуудвал динамик замуудын prerender-ийг хаадаг тул замыг зөвхөн дарах үед уншина.
  const handle = (e: MouseEvent<HTMLAnchorElement>) => {
    onClick?.(e);
    const id = href.startsWith("/#") ? href.slice(2) : null;
    const onLanding = window.location.pathname.replace(/\/$/, "") === BASE_PATH;
    if (!id || !onLanding || e.defaultPrevented || e.metaKey || e.ctrlKey || e.shiftKey) return;
    const el = document.getElementById(id);
    if (!el) return;
    e.preventDefault();
    el.scrollIntoView({ behavior: "smooth", block: "start" });
    window.history.pushState(null, "", `${BASE_PATH}/#${id}`);
  };

  return <Link href={href} onClick={handle} {...rest} />;
}
