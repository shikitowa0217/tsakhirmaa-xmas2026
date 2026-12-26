import type { MetadataRoute } from "next";
import { BASE_PATH, SITE_URL } from "@/lib/event";

// /xmas2026/robots.txt — host nginx /robots.txt-ийг энд дамжуулна (deploy/nginx). Замууд basePath-тай бүтнээрээ.
export default function robots(): MetadataRoute.Robots {
  const p = BASE_PATH;
  return {
    rules: {
      userAgent: "*",
      allow: `${p}/`,
      disallow: [
        `${p}/admin`,
        `${p}/desk`,
        `${p}/api/`,
        `${p}/django-admin/`,
        `${p}/tickets/my`,
        `${p}/tickets/checkout`,
        `${p}/contest/cosplay/registration`,
        `${p}/contest/cosplay/team`,
      ],
    },
    sitemap: `${SITE_URL}${p}/sitemap.xml`,
  };
}
