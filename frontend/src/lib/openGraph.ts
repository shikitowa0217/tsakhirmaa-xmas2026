import type { Metadata } from "next";
import { EVENT_NAME, SITE_URL, img } from "./event";

/**
 * Facebook, Messenger зэрэгт share хийхэд харагдах картын нийтлэг хэсэг. og:title, og:description-ийг Next хуудас бүрийн
 * title, description-оос авна. Next openGraph-ийг бүхлээр нь солидог тул хуудас дээр өөрчлөхдөө энэ объектыг задалж нэмнэ.
 */
export const OPEN_GRAPH = {
  type: "website",
  siteName: EVENT_NAME,
  locale: "mn_MN",
  // Бүтэн URL: metadataBase нь basePath-тай тул img()-ийн замыг шууд өгвөл /xmas2026 давхардана.
  images: [{ url: `${SITE_URL}${img("og-cover.jpg")}`, width: 1200, height: 630, type: "image/jpeg", alt: EVENT_NAME }],
} satisfies Metadata["openGraph"];
