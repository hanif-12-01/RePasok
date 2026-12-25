// Hero halaman publik: brief Landing V3, uji V01, V02, V03, V12.
// Angka yang diperiksa berasal dari fixture simulator, sama dengan yang dipakai halaman.
import { expect, test, type Page } from "@playwright/test";

const hero = (page: Page) => page.locator("section[aria-labelledby=judul]");
const scene = (page: Page) => hero(page).locator("div[data-turn]");
const pin = (page: Page, name: string) => hero(page).getByRole("button", { name: new RegExp(`^${name}`) });
const info = (page: Page) => hero(page).locator("[aria-live=polite]");
const button = (page: Page, name: string) => hero(page).getByRole("button", { name, exact: true });

/** Pembanding jadwal dan petunjuknya baru muncul setelah pengunjung memilih menjelajah. */
const explore = (page: Page) => button(page, "Jelajahi gambar ini").click();

/** Buka halaman dan catat semua galat di konsol. */
async function open(page: Page) {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await page.goto("/");
  return errors;
}

async function ready(page: Page) {
  await expect(hero(page).locator("[data-stage-3d=true]")).toBeVisible({ timeout: 20_000 });
}

const value = async (page: Page, key: string) => Number(await scene(page).getAttribute(`data-${key}`));

async function noOverflow(page: Page) {
  expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);
}

test.describe("V01 hero terbaca tanpa login", () => {
  test("desktop 1440x900: judul, CTA, dan model ada, tanpa bar kontrol atau label status di layar pertama", async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    const errors = await open(page);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Atur ulang jadwal pasokan sebelum stok habis");
    await expect(hero(page).getByRole("link", { name: "Coba demo" })).toHaveAttribute("href", "#coba");
    await expect(hero(page).getByRole("link", { name: "Masuk ke aplikasi" })).toHaveAttribute("href", "/login");
    await ready(page);
    await expect(hero(page).getByText("Contoh jaringan distribusi · Data sintetis")).toBeInViewport();
    await expect(button(page, "Usulan RePasok")).toHaveCount(0);
    await explore(page);
    await expect(button(page, "Kondisi awal")).toBeFocused();
    await expect(button(page, "Usulan RePasok")).toBeInViewport({ ratio: 1 });
    for (const name of ["Putar ke kiri", "Perbesar", "Jeda gerak", "Reset tampilan", "Tampilan ringan"])
      await expect(button(page, name)).toHaveCount(0);
    await button(page, "Usulan RePasok").click();
    await expect(hero(page).getByText("Belum disetujui", { exact: true })).toHaveCount(0);
    await noOverflow(page);
    expect(await page.locator("canvas").count()).toBe(1);
    expect(errors).toEqual([]);
  });

  test("laptop 1366x768: seluruh hero muat di layar pertama", async ({ page }) => {
    await page.setViewportSize({ width: 1366, height: 768 });
    await open(page);
    await ready(page);
    await explore(page);
    await expect(hero(page).getByText("Seret model untuk memutar", { exact: false })).toBeInViewport({ ratio: 1 });
    await noOverflow(page);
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
    await ready(page);
    await page.waitForTimeout(500);
    expect(await page.evaluate(() => (window as unknown as { cls: number }).cls)).toBeLessThan(0.02);
  });

  test.describe("ponsel 390x844", () => {
    test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });

    test("tampilan ringan dulu, semua titik dan mode ada, 3D bisa dinyalakan", async ({ page }) => {
      const errors = await open(page);
      await expect(page.getByRole("heading", { level: 1 })).toBeInViewport({ ratio: 1 });
      await expect(hero(page).getByRole("link", { name: "Coba demo" })).toBeInViewport({ ratio: 1 });
      expect(await page.locator("canvas").count()).toBe(0);
      for (const name of ["Gudang", "Toko A", "Toko B", "Toko C"]) await expect(pin(page, name)).toBeVisible();
      await pin(page, "Toko B").tap();
      await expect(info(page)).toContainText("30 dari 40 unit");
      await noOverflow(page);
      await page.locator("#masalah").getByRole("button", { name: "Aktifkan 3D" }).tap();
      await hero(page).locator("[data-stage]").scrollIntoViewIfNeeded();
      await ready(page);
      expect(await page.locator("canvas").count()).toBe(1);
      await expect(info(page)).toContainText("30 dari 40 unit");
      await noOverflow(page);
      expect(errors).toEqual([]);
    });
  });

  for (const width of [320, 390]) test.describe(`layar ${width}`, () => {
    test.use({ viewport: { width, height: 640 }, hasTouch: true, isMobile: true });

    test("tanpa gulir mendatar dan label toko tidak bertumpuk", async ({ page }) => {
      await open(page);
      await explore(page);
      for (const mode of ["Kondisi awal", "Usulan RePasok"]) {
        await button(page, mode).click();
        const boxes = [];
        for (const name of ["Toko A", "Toko B", "Toko C"]) boxes.push((await pin(page, name).boundingBox())!);
        for (let i = 1; i < boxes.length; i++)
          expect(boxes[i].x).toBeGreaterThanOrEqual(boxes[i - 1].x + boxes[i - 1].width);
      }
      await noOverflow(page);
    });
  });
});

test.describe("V02 model 3D benar-benar bisa dijelajahi", () => {
  test("seret memutar sampai batasnya, pilih titik memindah fokus dan info", async ({ page }) => {
    await open(page);
    await ready(page);
    const box = (await scene(page).boundingBox())!;
    const from = { x: box.x + box.width * 0.3, y: box.y + box.height * 0.75 }; // jalan di depan Toko A
    await page.mouse.move(from.x, from.y);
    await page.mouse.down();
    await page.mouse.move(from.x - 90, from.y, { steps: 6 });
    await page.mouse.up();
    await expect.poll(() => value(page, "turn")).toBeGreaterThan(10);

    for (const [name, text] of [
      ["Gudang", "Memasok Toko A, B, dan C"],
      ["Toko B", "30 dari 40 unit"],
      ["Toko C", "28 dari 40 unit"],
      ["Toko A", "12 dari 30 unit"],
    ]) {
      const before = await pin(page, name).boundingBox();
      await pin(page, name).click();
      await expect(pin(page, name)).toHaveAttribute("aria-pressed", "true");
      await expect(info(page)).toContainText(text);
      await expect.poll(() => value(page, "zoom")).toBeGreaterThan(1.1);
      await expect.poll(async () => (await pin(page, name).boundingBox())?.x).not.toBe(before?.x);
    }

    for (let i = 0; i < 4; i++) {
      await page.mouse.move(from.x, from.y);
      await page.mouse.down();
      await page.mouse.move(from.x - 160, from.y, { steps: 4 });
      await page.mouse.up();
    }
    await expect.poll(() => value(page, "turn")).toBe(25);
  });

  test("model diam sampai pengguna menggerakkannya", async ({ page }) => {
    await open(page);
    await ready(page);
    const still = await value(page, "heading");
    await page.waitForTimeout(900);
    expect(await value(page, "heading")).toBe(still);
  });
});

test("mode hemat data dan memori kecil memulai dari tampilan ringan", async ({ page, context }) => {
  await page.addInitScript(() => Object.defineProperty(navigator, "connection", { value: { saveData: true } }));
  await open(page);
  await expect(page.locator("#masalah").getByRole("button", { name: "Aktifkan 3D" })).toBeVisible();
  await expect(page.locator("canvas")).toHaveCount(0);
  const small = await context.newPage();
  await small.addInitScript(() => Object.defineProperty(navigator, "deviceMemory", { value: 2 }));
  await open(small);
  await expect(small.locator("#masalah").getByRole("button", { name: "Aktifkan 3D" })).toBeVisible();
  await expect(small.locator("canvas")).toHaveCount(0);
});

test("V03 ganti jadwal: tanggal A dan B bertukar, tetap belum disetujui, kendaraan diam", async ({ page }) => {
  await open(page);
  await ready(page);
  await explore(page);
  await expect(button(page, "Kondisi awal")).toHaveAttribute("aria-pressed", "true");
  await expect(pin(page, "Toko A")).toHaveText("Toko AH6");
  await expect(pin(page, "Toko B")).toHaveText("Toko BH2");
  await expect(pin(page, "Toko C")).toHaveText("Toko CH2");
  expect(await value(page, "routes")).toBe(0);
  const van = await scene(page).getAttribute("data-van");
  expect(van).toBeTruthy();

  await button(page, "Usulan RePasok").click();
  await expect(pin(page, "Toko A")).toHaveText("Toko AH6H2");
  await expect(pin(page, "Toko B")).toHaveText("Toko BH2H6");
  await expect(pin(page, "Toko C")).toHaveText("Toko CH2");
  await expect(info(page)).toContainText("belum disetujui");
  await expect(hero(page).getByText("Alur informasi jadwal, bukan pengiriman barang")).toBeVisible();
  await expect.poll(() => value(page, "routes")).toBe(2);
  expect(await scene(page).getAttribute("data-van")).toBe(van);
  await expect(info(page)).toContainText("Kiriman H6 → H2");
  await expect(info(page)).toContainText("12 → 0 unit");
  await pin(page, "Toko B").click();
  await expect(info(page)).toContainText("Kiriman H2 → H6");
  await expect(info(page)).toContainText("6 → 0 unit");

  await button(page, "Kondisi awal").click();
  await expect(pin(page, "Toko A")).toHaveText("Toko AH6");
  await expect.poll(() => value(page, "routes")).toBe(0);
});

test.describe("V12 tanpa 3D halaman tetap utuh", () => {
  async function stillWorks(page: Page) {
    await explore(page);
    await expect(hero(page).getByText("Pilih titik pada gambar", { exact: false })).toBeVisible({ timeout: 20_000 });
    await expect(hero(page).getByRole("img")).toBeVisible();
    await expect(page.locator("canvas")).toHaveCount(0);
    await button(page, "Usulan RePasok").click();
    await expect(pin(page, "Toko A")).toHaveText("Toko AH6H2");
    await pin(page, "Toko B").click();
    await expect(info(page)).toContainText("Kiriman H2 → H6");
    // demo persetujuan di bawah hero tidak bergantung pada 3D
    for (const step of [
      "Distributor: cari jadwal aman",
      "Distributor: terbitkan usulan",
      "Toko A: setuju",
      "Toko B: setuju",
      "Distributor: sahkan pertukaran",
    ])
      await page.getByRole("button", { name: step }).click();
    await expect(page.getByText("Pertukaran A dan B tercatat", { exact: false })).toBeVisible();
  }

  test("model gagal diunduh", async ({ page }) => {
    await page.route("**/network.glb", (route) => route.fulfill({ status: 500, body: "" }));
    await open(page);
    await stillWorks(page);
    await page.unroute("**/network.glb");
    await page.locator("#masalah").getByRole("button", { name: "Coba 3D lagi" }).click();
    await hero(page).scrollIntoViewIfNeeded();
    await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
    await ready(page);
  });

  test.describe("tanpa JavaScript", () => {
    test.use({ javaScriptEnabled: false });

    test("judul, tautan, gambar, dan angka tetap ada; tidak ada tombol mati", async ({ page }) => {
      await page.goto("/");
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      await expect(hero(page).getByRole("link", { name: "Coba demo" })).toBeVisible();
      await expect(hero(page).getByRole("img")).toBeVisible();
      await expect(hero(page).getByText("12 dari 30 unit", { exact: false })).toBeVisible();
      await expect(hero(page).getByRole("button")).toHaveCount(0);
    });
  });

  test("WebGL dimatikan", async ({ page }) => {
    await page.addInitScript(() => {
      const original = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, type: string, ...rest: unknown[]) {
        return type.startsWith("webgl") ? null : original.apply(this, [type, ...rest] as never);
      } as typeof original;
    });
    const errors = await open(page);
    await stillWorks(page);
    expect(errors.filter((message) => !message.includes("WebGL"))).toEqual([]);
  });
});
