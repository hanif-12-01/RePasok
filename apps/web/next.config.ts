import type { NextConfig } from "next";

const apiInternalUrl = process.env.API_INTERNAL_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  // Hanya untuk citra server (apps/web/Dockerfile); `next start` lokal tidak berubah.
  output: process.env.NEXT_OUTPUT === "standalone" ? "standalone" : undefined,
  // Rewrite lokal agar antarmuka & API berada pada satu origin (`/api/*`),
  // selaras dengan Draf Teknis 0.1 hlm. 11 dan kebutuhan cookie HttpOnly/CSRF.
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `${apiInternalUrl}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;
