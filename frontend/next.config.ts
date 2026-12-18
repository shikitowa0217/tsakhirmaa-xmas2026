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
    // /api proxy нь хүсэлтийн биеийг санах ойд буферлэдэг (анхдагч 10MB). nginx-ийн client_max_body_size-тай ижил.
    proxyClientMaxBodySize: "200mb",
  },
  async rewrites() {
    // source нь basePath-тай автоматаар /xmas2026/api/... болно.
    const api = { source: "/api/:path*", destination: `${BACKEND_URL}${BASE_PATH}/api/:path*/` };
    if (process.env.NODE_ENV !== "development") return [api];
    // Local: One Piece TCG сайтыг (optcg/, порт 3001) энэ порт дээр давхар харуулна — нэвтрэлт нь localStorage-аар
    // дундаа тул хаяг (origin) нь нэг байх ёстой. Production-д үүнийг nginx хийнэ.
    // Домэйны үндэс (/) → сонголтын хуудас (src/app/portal). basePath-аас гадуурх замыг дотооддоо rewrite хийх
    // боломжгүй тул өөр рүүгээ proxy хийнэ — production-д nginx `location = /` яг үүнийг хийдэг.
    const self = `http://localhost:${process.env.PORT ?? 3000}`;
    return [
      api,
      { source: "/", destination: `${self}${BASE_PATH}/portal`, basePath: false as const },
      { source: "/optcg", destination: "http://localhost:3001/optcg", basePath: false as const },
      { source: "/optcg/:path*", destination: "http://localhost:3001/optcg/:path*", basePath: false as const },
    ];
  },
};

export default nextConfig;
