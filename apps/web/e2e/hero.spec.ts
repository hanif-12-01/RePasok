// Hero halaman publik dan foto-fotonya.
import { expect, test, type Page } from "@playwright/test";

const hero = (page: Page) => page.locator("section[aria-labelledby=judul]");

async function open(page: Page) {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await page.goto("/");
  return errors;
}

for (const [width, height] of [[1920, 1080], [1440, 900], [1366, 768], [768, 1024], [390, 844], [320, 640]] as const)
  test(`hero ${width}x${height}: judul dan tombol di layar pertama, foto termuat, tanpa kontrol lama`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    const errors = await open(page);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Barang harus tiba sebelum rak kosong.");
    await expect(page.getByRole("heading", { level: 1 })).toBeInViewport({ ratio: 1 });
    await expect(hero(page).getByRole("link", { name: "Coba simulasi" })).toBeInViewport({ ratio: 1 });
    await expect(hero(page).getByRole("link", { name: "Coba simulasi" })).toHaveAttribute("href", "#coba");
    await expect(hero(page).getByRole("link", { name: "Lihat cara kerja" })).toHaveAttribute("href", "#cara-kerja");
    await expect(hero(page).getByRole("img")).toBeInViewport();
    await expect
      .poll(() => hero(page).getByRole("img").evaluate((img: HTMLImageElement) => img.complete && img.naturalWidth > 0))
      .toBe(true);
    // diminta dihapus: bar kontrol tampilan dan label status di atas gambar
    await expect(hero(page).getByRole("button")).toHaveCount(0);
    await expect(hero(page).getByText("Belum disetujui")).toHaveCount(0);
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
    expect(errors).toEqual([]);
  });

test("memuat tanpa pergeseran tata letak yang terasa", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.addInitScript(() => {
    const shift = window as unknown as { cls: number };
    shift.cls = 0;
    new PerformanceObserver((list) => {
      for (const entry of list.getEntries() as unknown as { value: number; hadRecentInput: boolean }[])
        if (!entry.hadRecentInput) shift.cls += entry.value;
    }).observe({ type: "layout-shift", buffered: true });
  });
  await open(page);
  await page.waitForTimeout(800);
  expect(await page.evaluate(() => (window as unknown as { cls: number }).cls)).toBeLessThan(0.02);
});

test("semua foto halaman ada dan punya keterangan", async ({ page }) => {
  await open(page);
  const photos = await page.evaluate(async () =>
    Promise.all(
      [...document.images].map(async (img) => {
        const files = [img.src, ...img.srcset.split(",").map((part) => part.trim().split(" ")[0])];
        const found = await Promise.all(files.map(async (file) => (await fetch(file)).ok));
        return { src: img.src, ok: found.every(Boolean), named: img.alt !== "" || img.ariaHidden === "true" };
      }),
    ),
  );
  expect(photos).toHaveLength(10);
  expect(photos.filter((photo) => !photo.ok || !photo.named)).toEqual([]);
  await expect(page.locator("footer")).toContainText("Foto ilustrasi dari Pexels");
});

test.describe("tanpa JavaScript", () => {
  test.use({ javaScriptEnabled: false });

  test("judul, tautan, foto, dan angka tetap ada; tidak ada tombol mati", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(hero(page).getByRole("link", { name: "Coba simulasi" })).toBeVisible();
    await expect(hero(page).getByRole("img")).toBeVisible();
    await expect(page.locator("#masalah").getByText("12 unit permintaan tak terpenuhi")).toBeVisible();
    await expect(page.locator("#masalah").getByRole("button", { name: "Putar 7 hari" })).toBeHidden();
  });
});
