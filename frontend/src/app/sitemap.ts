import type { MetadataRoute } from "next";
import { BASE_PATH, SITE_URL } from "@/lib/event";

const PAGES = ["/", "/tickets", "/contest/cosplay", "/faq", "/privacy", "/terms"];

export default function sitemap(): MetadataRoute.Sitemap {
  return PAGES.map((path) => ({
    url: `${SITE_URL}${BASE_PATH}${path === "/" ? "/" : path}`,
    changeFrequency: "weekly",
    priority: path === "/" ? 1 : 0.6,
  }));
}
