import { test } from "@playwright/test";

// Placeholder tes E2E tiga pihak (Draf Teknis 0.1 hlm. 3, 10, 11).
// Sengaja di-skip sampai dependensi web, API, DB, dan autentikasi selesai.
test.skip("alur persetujuan tiga pihak (A, B/C, dan distributor)", async ({ page }) => {
  await page.goto("/");
});
