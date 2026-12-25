// Bagian di bawah hero: brief Landing V3, uji V04-V11, V13, V15, V16.
// Angka pembanding dibaca dari fixture simulator yang sama dengan halaman, kecuali angka yang ditulis di brief.
import { expect, test, type Page } from "@playwright/test";

import { SCENARIOS, totals } from "@/lib/landing";

const { ab } = SCENARIOS.cases;
const problem = (page: Page) => page.locator("#masalah");
const tour = (page: Page) => page.locator("#cara-kerja");
const lab = (page: Page) => page.locator("#simulasi");
const agent = (page: Page) => page.locator("#kendali-ai");
const demo = (page: Page) => page.locator("#coba");
const scene = (page: Page, id: string) => page.locator(`${id} div[data-turn]`);

async function open(page: Page) {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await page.goto("/");
  return errors;
}

/** Posisi kendaraan sesudah model demo selesai dimuat. Model baru dimuat saat adegannya terlihat. */
async function van(page: Page) {
  await demo(page).locator("[data-stage-3d]").scrollIntoViewIfNeeded();
  await expect(scene(page, "#coba")).toHaveAttribute("data-van", /\d/, { timeout: 20_000 });
  return scene(page, "#coba").getAttribute("data-van");
}

/** Rak, grafik, dan pemutar hari ada di rincian yang tertutup. */
const openDays = (page: Page) => lab(page).getByText("Lihat stok hari demi hari").click();

const press = (page: Page, name: string) => demo(page).getByRole("button", { name, exact: true }).click();
const status = (page: Page) => demo(page).locator("[data-phase] > strong").first();
const calendar = (page: Page, name: string) => demo(page).getByRole("list", { name });

/** Sampai satu persetujuan Toko A pada usulan A-B. */
async function approvedByA(page: Page) {
  await press(page, "Distributor: cari jadwal aman");
  await press(page, "Distributor: terbitkan usulan");
  await press(page, "Toko A: setuju");
}

test("Tantangan: satu hari menggerakkan kedua toko", async ({ page }) => {
  await open(page);
  const days = (shop: string) => problem(page).getByRole("group", { name: `Stok akhir hari Toko ${shop}` });
  await expect(problem(page).getByText("12 unit permintaan tak terpenuhi")).toBeVisible();
  await expect(problem(page).getByText("6 unit melebihi kapasitas rak")).toBeVisible();
  await days("A").getByRole("button", { name: /^H3/ }).click();
  await expect(problem(page).getByRole("status")).toHaveText("Akhir H3 Toko A: 0 unit. Toko B: 44 unit, 4 di luar rak.");
  await expect(problem(page).getByText("0 dari 30 unit", { exact: true })).toBeVisible();
  await days("B").getByRole("button", { name: /^H2/ }).click();
  await expect(problem(page).getByText("46 dari 40 unit", { exact: true })).toBeVisible();
  await expect(days("A").locator("[aria-pressed=true]")).toHaveAccessibleName(/^H2/);
  await problem(page).getByRole("button", { name: "Putar 7 hari" }).click();
  await expect(problem(page).getByRole("status")).toContainText("Akhir H7", { timeout: 20_000 });
  // rak 3D mengikuti hari yang dipilih
  await problem(page).getByRole("button", { name: /^H3/ }).first().click();
  await problem(page).locator("[data-stage-3d]").scrollIntoViewIfNeeded();
  await expect(scene(page, "#masalah")).toHaveAttribute("data-cartons", /^A:0 /, { timeout: 20_000 });
});

test("foto hanya tiga, semuanya di Tantangan dan termuat", async ({ page }) => {
  await open(page);
  const photos = page.locator('img[src*="/landing/foto/"], img[srcset*="/landing/foto/"]');
  await expect(photos).toHaveCount(3);
  for (const photo of await photos.all()) {
    await photo.scrollIntoViewIfNeeded();
    await expect.poll(() => photo.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBeGreaterThan(0);
  }
  await expect(problem(page).locator('img[src*="/landing/foto/"]')).toHaveCount(3);
});

test.describe("V04 tur empat bab", () => {
  test("tombol memindahkan bab; satu bab terlihat dan satu kanvas", async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await open(page);
    for (const [i, title] of ["Deteksi", "Cari alternatif", "Uji rencana", "Ajukan"].entries()) {
      await tour(page).getByRole("button", { name: `Bab ${i + 1}: ${title}` }).click();
      await expect(tour(page).locator("[data-active='true'] h3")).toHaveText(title, { timeout: 15_000 });
      await expect(tour(page).getByRole("button", { name: `Bab ${i + 1}: ${title}` })).toHaveAttribute("aria-current", "step");
      await expect(tour(page).locator("h3:visible")).toHaveCount(1);
      expect(await page.locator("canvas").count()).toBeLessThanOrEqual(1);
    }
    await expect(tour(page).getByText("Masih draf · belum disetujui")).toBeVisible();
    await expect(tour(page).getByRole("button", { name: "Berikutnya" })).toBeDisabled();
    await tour(page).getByRole("button", { name: "Sebelumnya" }).click();
    await expect(tour(page).locator("[data-active='true'] h3")).toHaveText("Uji rencana");
  });
});

test.describe("V05 dan V06 pembanding jadwal", () => {
  test("hari dan jadwal menggerakkan kalender, rak, dan grafik bersama", async ({ page }) => {
    await open(page);
    await expect(lab(page).getByRole("slider", { name: "Hari" })).toBeHidden();
    await openDays(page);
    const root = lab(page).locator("[data-day]");
    const units = (shop: string) => lab(page).locator(`[data-shop=${shop}] [data-units]`);
    await lab(page).getByRole("button", { name: "H3", exact: true }).click();
    await expect(units("A")).toHaveText("0 dari 30 unit");
    await expect(units("B")).toHaveText("44 dari 40 unit");
    await expect(lab(page).getByText("H3: awal 0 · usulan 20 unit")).toBeVisible();
    await expect(lab(page).getByRole("list", { name: "Hari tiba pada jadwal awal" })).toContainText("H6");

    await lab(page).getByRole("button", { name: "Usulan RePasok" }).click();
    await expect(units("A")).toHaveText("20 dari 30 unit");
    await expect(units("B")).toHaveText("24 dari 40 unit");
    await expect(lab(page).getByRole("status")).toHaveText("Akhir H3, usulan (belum disetujui)");

    for (let day = 1; day <= 7; day++) {
      await lab(page).getByRole("slider", { name: "Hari" }).fill(String(day));
      await expect(root).toHaveAttribute("data-day", String(day));
      await expect(units("A")).toHaveAttribute("data-units", String(ab.proposed.closing.a[day - 1]));
      await expect(units("B")).toHaveAttribute("data-units", String(ab.proposed.closing.partner[day - 1]));
    }
    await lab(page).getByRole("button", { name: "Reset" }).click();
    await expect(root).toHaveAttribute("data-day", "1");
    await expect(root).toHaveAttribute("data-schedule", "awal");
  });

  test("putar 7 hari berhenti di H7 dan bisa dijeda", async ({ page }) => {
    await open(page);
    await expect(lab(page).getByRole("slider", { name: "Hari" })).toBeHidden();
    await openDays(page);
    const root = lab(page).locator("[data-day]");
    await lab(page).getByRole("button", { name: "Putar 7 hari" }).click();
    await expect(root).toHaveAttribute("data-day", "3", { timeout: 5_000 });
    await lab(page).getByRole("button", { name: "Jeda" }).click();
    const held = await root.getAttribute("data-day");
    await page.waitForTimeout(1_100);
    await expect(root).toHaveAttribute("data-day", held!);
    await lab(page).getByRole("button", { name: "Putar 7 hari" }).click();
    await expect(root).toHaveAttribute("data-day", "7", { timeout: 9_000 });
    await expect(lab(page).getByRole("button", { name: "Putar 7 hari" })).toBeVisible();
  });

  test("hasil 12 ke 0, 6 ke 0, 4 dari 4 sama dengan fixture, di pembanding", async ({ page }) => {
    await open(page);
    expect([totals(ab, "baseline"), totals(ab, "proposed")]).toMatchObject([
      { shortageA: 12, excessPartner: 6 },
      { shortageA: 0, excessPartner: 0, safeCount: 4 },
    ]);
    const results = lab(page).locator("dl dd");
    await expect(results).toHaveText(["12 → 0", "6 → 0", "4/4"]);
    await expect(lab(page).getByText("Simulasi · Data sintetis")).toBeVisible();
    const rows = lab(page).locator("[role=region] tbody tr");
    await expect(rows).toHaveCount(4);
    for (const [i, s] of ab.proposed.scenarios.entries()) {
      const first = ab.baseline.scenarios[i];
      await expect(rows.nth(i).locator("td")).toHaveText([
        String(first.shortageA),
        String(s.shortageA),
        String(first.excessPartner),
        String(s.excessPartner),
        String(s.shortagePartner),
        "Aman",
      ]);
    }
  });
});

test.describe("V07-V11 persetujuan", () => {
  test("V07 baru Toko A yang setuju: distributor tidak bisa mengesahkan, jadwal tetap", async ({ page }) => {
    await open(page);
    await approvedByA(page);
    await expect(status(page)).toHaveText("Menunggu toko");
    await expect(demo(page).getByRole("button", { name: "Distributor: sahkan pertukaran" })).toBeDisabled();
    await expect(calendar(page, "Jadwal resmi di simulasi")).toContainText("H6");
    await expect(demo(page).getByText("Kendaraan belum berangkat")).toBeVisible();
  });

  test("V08-V10 kebutuhan B naik, A-C diuji ulang, dua persetujuan baru, lalu disahkan", async ({ page }) => {
    const errors = await open(page);
    await approvedByA(page);
    await press(page, "Kebutuhan Toko B naik");
    await expect(status(page)).toHaveText("Tidak berlaku");
    await expect(demo(page).getByText("2 dari 4", { exact: false })).toBeVisible();
    await expect(demo(page).getByText("Persetujuan batal")).toBeVisible();
    await expect(demo(page).getByRole("button", { name: /sahkan/ })).toHaveCount(0);
    await expect(agent(page).getByText("A–B FRAGILE, aman 2/4", { exact: false })).toBeVisible();

    await press(page, "Lihat hasil analisis ulang");
    await expect(status(page)).toHaveText("Draf");
    await expect(agent(page).getByText("A–C, belum berlaku", { exact: false })).toBeVisible();
    await expect(demo(page).getByText("Setuju", { exact: true })).toHaveCount(0);

    await press(page, "Distributor: terbitkan usulan");
    await press(page, "Toko A: setuju");
    await expect(demo(page).getByRole("button", { name: "Distributor: sahkan pertukaran" })).toBeDisabled();
    await press(page, "Toko C: setuju");
    await expect(demo(page).getByText("Kendaraan belum berangkat")).toBeVisible();
    const parked = await van(page);

    await press(page, "Distributor: sahkan pertukaran");
    await expect(status(page)).toHaveText("Disahkan");
    await expect(demo(page).getByText("Pertukaran A dan C tercatat dalam simulasi", { exact: false })).toContainText(
      "tetap 20 unit",
    );
    await expect(demo(page).getByText("Toko B tetap pada jadwal awal", { exact: false })).toBeVisible();
    await expect(demo(page).getByText("giliran H2 sampai di Toko A", { exact: false })).toBeVisible({ timeout: 10_000 });
    expect(await scene(page, "#coba").getAttribute("data-van")).not.toBe(parked);
    const days = await calendar(page, "Jadwal resmi di simulasi").locator("b, strong, [data-day]").allTextContents();
    expect(days.join(" ")).toMatch(/H2.*H2.*H6/);
    expect(errors).toEqual([]);
  });

  test("mengesahkan tanpa menggulir dulu tetap menampilkan adegan dan hasilnya", async ({ page }) => {
    await open(page);
    await approvedByA(page);
    await press(page, "Toko B: setuju");
    await press(page, "Distributor: sahkan pertukaran");
    await expect(demo(page).locator("[data-stage-3d]")).toBeInViewport({ ratio: 0.9 });
    await expect(demo(page).getByText("giliran H2 sampai di Toko A", { exact: false })).toBeVisible({ timeout: 20_000 });
    await expect(calendar(page, "Jadwal resmi di simulasi")).toContainText("H6");
  });

  test("V11 menolak sebelum disahkan: tidak ada yang berubah, lalu reset", async ({ page }) => {
    await open(page);
    await press(page, "Distributor: cari jadwal aman");
    await press(page, "Distributor: terbitkan usulan");
    const parked = await van(page);
    await press(page, "Toko B: tolak");
    await expect(status(page)).toHaveText("Ditolak");
    await expect(demo(page).getByText("Toko B menolak", { exact: false })).toBeVisible();
    await expect(demo(page).getByRole("button", { name: /sahkan|setuju/ })).toHaveCount(0);
    await page.waitForTimeout(600);
    expect(await scene(page, "#coba").getAttribute("data-van")).toBe(parked);
    await press(page, "Ulangi dari awal");
    await expect(status(page)).toHaveText("Belum ada usulan");
    await expect(demo(page).getByRole("button", { name: "Distributor: cari jadwal aman" })).toBeVisible();
  });
});

test.describe("V13 papan ketik, gerak dikurangi, dan layar kecil", () => {
  test("alur persetujuan selesai hanya dengan papan ketik, fokus tidak hilang", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await open(page);
    await demo(page).getByRole("button", { name: "Distributor: cari jadwal aman" }).focus();
    for (const next of ["Distributor: terbitkan usulan", "Toko A: setuju", "Toko B: setuju", "Distributor: sahkan pertukaran", ""]) {
      await page.keyboard.press("Enter");
      await expect.poll(() => page.evaluate(() => document.activeElement?.closest("#coba") !== null)).toBe(true);
      for (let i = 0; next && i < 8; i++) {
        await page.keyboard.press("Tab");
        if ((await page.evaluate(() => document.activeElement?.textContent)) === next) break;
      }
      if (next) await expect(demo(page).getByRole("button", { name: next })).toBeFocused();
    }
    await expect(status(page)).toHaveText("Disahkan");
    await expect(demo(page).getByText("giliran H2 sampai di Toko A", { exact: false })).toBeVisible({ timeout: 5_000 });
  });

  test("gerak dikurangi: semua isi tur terjangkau", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await open(page);
    await tour(page).getByRole("button", { name: "Berikutnya" }).click();
    await expect(tour(page).locator("[data-active='true'] h3")).toHaveText("Cari alternatif");
    await tour(page).getByRole("button", { name: "Bab 1: Deteksi" }).click();
    await expect(tour(page).getByText("Tiba", { exact: true })).toBeVisible();
  });

  for (const [width, height] of [[1440, 900], [1366, 768], [768, 1024], [390, 844], [320, 640]] as const)
    test(`${width}x${height}: tanpa gulir mendatar, target sentuh cukup besar`, async ({ page }) => {
      await page.setViewportSize({ width, height });
      await open(page);
      await approvedByA(page);
      expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
      const small = await page.evaluate(() =>
        [...document.querySelectorAll<HTMLElement>("main button, header a, footer a, main a, summary")]
          // tautan di dalam kalimat dikecualikan, sama seperti WCAG 2.5.8 (inline)
          .filter((el) => el.checkVisibility() && !el.closest("nextjs-portal") && !el.matches("footer p a"))
          .map((el) => {
            // label toko memperluas area sentuhnya dengan ::after
            const { width, height } = el.getBoundingClientRect();
            const extra = getComputedStyle(el, "::after");
            const grow = (side: "top" | "left") => (extra.content === "none" ? 0 : Math.max(0, -2 * parseFloat(extra[side]) || 0));
            return { name: el.textContent, box: { width: width + grow("left"), height: height + grow("top") } };
          })
          .filter(({ box }) => box.width > 1 && (box.height < 43.5 || box.width < 32))
          .map(({ name, box }) => `${name} ${Math.round(box.width)}x${Math.round(box.height)}`),
      );
      expect(small).toEqual([]);
    });

  test.describe("ponsel", () => {
    test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });

    test("menu, bab tur, tab grafik, dan persetujuan jalan tanpa 3D", async ({ page }) => {
      await open(page);
      await page.getByText("Menu", { exact: true }).tap();
      await page.getByRole("navigation", { name: "Navigasi ponsel" }).getByRole("link", { name: "Cara kerja" }).tap();
      await expect(page.locator("header details")).not.toHaveAttribute("open", "");
      await tour(page).getByRole("button", { name: "Berikutnya" }).tap();
      await expect(tour(page).getByRole("heading", { name: "Cari alternatif" })).toBeVisible();
      await expect(tour(page).getByRole("heading", { name: "Deteksi" })).toBeHidden();
      await openDays(page);
      await lab(page).getByRole("group", { name: "Grafik toko" }).getByRole("button", { name: "Toko B" }).tap();
      await expect(lab(page).getByText("Stok Toko B, akhir hari")).toBeVisible();
      await expect(lab(page).getByText("Stok Toko A, akhir hari")).toBeHidden();
      await approvedByA(page);
      await press(page, "Toko B: setuju");
      await press(page, "Distributor: sahkan pertukaran");
      await expect(demo(page).getByText("giliran H2 sampai di Toko A", { exact: false })).toBeVisible({ timeout: 10_000 });
      await expect(page.locator("canvas")).toHaveCount(0);
    });
  });
});

for (const [width, height] of [[1440, 900], [390, 844]] as const)
  test(`Coba demo di hero langsung ke tombol pertama yang bisa ditekan, ${width}x${height}`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await open(page);
    const hero = page.locator("section[aria-labelledby=judul]");
    await expect(hero.getByRole("link", { name: "Masuk ke aplikasi" })).toHaveAttribute("href", "/login");
    await hero.getByRole("link", { name: "Coba demo" }).click();
    const first = demo(page).getByRole("button", { name: "Distributor: cari jadwal aman" });
    await expect(first).toBeInViewport({ ratio: 1 });
    await expect(agent(page).getByText("Belum dijalankan")).toHaveCount(5);
    await first.click();
    await expect(agent(page).getByText("A–B, belum berlaku", { exact: false })).toBeVisible();
    await expect(agent(page).getByText("Simulasi lokal, bukan panggilan model")).toBeVisible();
  });

test("header menandai bagian aktif dan warnanya mengikuti bagian", async ({ page }) => {
  await open(page);
  const nav = page.getByRole("navigation", { name: "Navigasi utama" });
  const header = page.locator("header[data-tone]");
  await expect(header).toHaveAttribute("data-tone", "dark");
  for (const name of ["Simulasi", "Cara kerja", "Tantangan"]) {
    await nav.getByRole("link", { name }).click();
    await expect(nav.locator("[aria-current]")).toHaveText(name);
    await expect(header).toHaveAttribute("data-tone", "light");
  }
});

test("V15 semua tautan punya tujuan; tidak ada panggilan API, model, atau pihak lain", async ({ page, baseURL }) => {
  const foreign: string[] = [];
  page.on("request", (request) => {
    if (/^(blob|data):/.test(request.url())) return;
    if (new URL(request.url()).origin !== new URL(baseURL!).origin || request.method() !== "GET")
      foreign.push(`${request.method()} ${request.url()}`);
  });
  const errors = await open(page);
  await approvedByA(page);
  await press(page, "Kebutuhan Toko B naik");
  await press(page, "Lihat hasil analisis ulang");
  for (const id of ["#masalah", "#cara-kerja", "#simulasi", "#kendali-ai", "#coba"]) {
    await page.locator(id).scrollIntoViewIfNeeded();
    await page.waitForTimeout(400);
    expect(await page.locator("canvas").count()).toBeLessThanOrEqual(1);
  }
  const dead = await page.evaluate(() =>
    [...document.querySelectorAll("a:not(footer p a)")]
      .map((a) => a.getAttribute("href") ?? "")
      .filter((href) => (href.startsWith("#") ? !document.getElementById(href.slice(1)) : href !== "https://github.com/hanif-12-01/RePasok-GDGOC-IPB-softdev")),
  );
  expect([...new Set(dead)]).toEqual(["/login"]); // satu-satunya tautan ke dalam aplikasi
  expect((await page.request.get("/login")).status()).toBe(200);
  // tujuh pembuat model 3D dan lisensinya wajib disebut (CC BY 4.0)
  const credits = await page.locator("footer p a").evaluateAll((all) => all.map((a) => (a as HTMLAnchorElement).href));
  expect(credits.filter((href) => href.startsWith("https://sketchfab.com/3d-models/"))).toHaveLength(7);
  expect(credits.filter((href) => !href.startsWith("https://sketchfab.com/"))).toEqual([
    "https://creativecommons.org/licenses/by/4.0/",
  ]);
  expect(foreign).toEqual([]);
  expect(errors).toEqual([]);
});

test("V16 halaman menyebut data sintetis dan tidak menjanjikan hal yang belum ada", async ({ page }) => {
  await open(page);
  const text = await page.locator("body").innerText();
  expect(text.match(/sintetis/gi)!.length).toBeGreaterThanOrEqual(4);
  expect(text).toContain("data sintetis dan tidak mengubah jadwal di aplikasi");
  expect(text).not.toMatch(/\d+\s?%|real[- ]?time|terbukti|pelanggan kami|dipercaya|testimoni|dijamin|TukarGiliran/i);
});
