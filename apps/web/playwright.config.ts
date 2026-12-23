import { defineConfig } from "@playwright/test";

// Kerangka awal konfigurasi E2E Playwright (belum dijalankan; dependensi belum diinstal).
// Lokasi dipisahkan ke `apps/web/e2e` agar berbagi runtime Node.js dengan aplikasi web.
export default defineConfig({
  testDir: "./e2e",
  use: {
    baseURL: process.env.PLAYWRIGHT_BASE_URL ?? "http://localhost:3000",
    trace: "on-first-retry",
  },
});
