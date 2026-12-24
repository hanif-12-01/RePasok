import { defineConfig } from "@playwright/test";

// Lokasi tes dipisahkan ke `apps/web/e2e` agar berbagi runtime Node.js dengan aplikasi web.
export default defineConfig({
  testDir: "./e2e",
  use: {
    baseURL: process.env.PLAYWRIGHT_BASE_URL ?? "http://localhost:3000",
    trace: "on-first-retry",
    // Isi PLAYWRIGHT_CHANNEL=msedge untuk memakai peramban yang sudah terpasang.
    channel: process.env.PLAYWRIGHT_CHANNEL,
    // WebGL perangkat lunak bila mesin penguji tanpa GPU.
    launchOptions: { args: ["--enable-unsafe-swiftshader"] },
  },
});
