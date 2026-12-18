import type { NextConfig } from "next";

// Backend нь xmas2026-тай нэг Django. Production-д nginx /xmas2026/api-г шууд Django руу чиглүүлнэ.
const BACKEND_URL = process.env.BACKEND_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  // Сайт tsahirmaa-haru.com/optcg доор ажиллана.
  basePath: "/optcg",
  output: "standalone",
  poweredByHeader: false,
  // Django-ийн URL-ууд "/"-ээр төгсдөг.
  skipTrailingSlashRedirect: true,
  async rewrites() {
    return [
      { source: "/xmas2026/api/:path*", destination: `${BACKEND_URL}/xmas2026/api/:path*/`, basePath: false },
    ];
  },
};

export default nextConfig;
