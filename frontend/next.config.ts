import type { NextConfig } from "next";

export const BASE_PATH = "/xmas2026";

// Local хөгжүүлэлтэд /xmas2026/api-г Django руу дамжуулна. Production-д nginx шууд Django руу чиглүүлнэ.
const BACKEND_URL = process.env.BACKEND_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  // Сайт tsahirmaa-haru.com/xmas2026 доор ажиллана.
  basePath: BASE_PATH,
  // Docker-д зөвхөн ажиллахад хэрэгтэй файлуудыг (.next/standalone) гаргана.
  output: "standalone",
  // X-Powered-By: Next.js толгойг илгээхгүй.
  poweredByHeader: false,
  env: { NEXT_PUBLIC_BASE_PATH: BASE_PATH },
  // Django-ийн URL-ууд "/"-ээр төгсдөг тул Next-ийн trailing slash redirect-ийг унтраана.
  skipTrailingSlashRedirect: true,
  cacheComponents: true,
  partialPrefetching: true,
  experimental: {
    // /api proxy нь хүсэлтийн биеийг санах ойд буферлэдэг (анхдагч 10MB). Бичлэг 150MB + зохиол 10MB (+ multipart) багтаана.
    proxyClientMaxBodySize: "170mb",
  },
  async rewrites() {
    // source нь basePath-тай автоматаар /xmas2026/api/... болно.
    return [{ source: "/api/:path*", destination: `${BACKEND_URL}${BASE_PATH}/api/:path*/` }];
  },
};

export default nextConfig;
