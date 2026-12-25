import { execFileSync } from "node:child_process";
import { mkdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname } from "node:path";
import { expect, test, type APIRequestContext, type Browser, type Page } from "@playwright/test";

// Alur tiga pihak pada API dan PostgreSQL nyata, dengan pekerja MODEL TIRUAN (MOCK).
// Jalankan lewat `scripts/uji-operasional.sh`; tanpa lingkungan itu tes dilewati.
const PASSWORD = process.env.DEMO_PASSWORD ?? "";
const PYTHON = process.env.E2E_PYTHON ?? "";
const FAIL_FILE = process.env.MOCK_FAIL_FILE ?? "";
const PHONE = { width: 390, height: 844 };
const SHOTS = process.env.E2E_SHOTS;

test.skip(!PYTHON || !PASSWORD, "Butuh scripts/uji-operasional.sh");
test.setTimeout(90_000);
test.use({ actionTimeout: 15_000 });
test.beforeEach(() => {
  if (FAIL_FILE) rmSync(FAIL_FILE, { force: true });
  python("-m", "tests.reset_demo");
});

function python(...args: string[]) {
  execFileSync(PYTHON, args, { cwd: "../api", stdio: "pipe" });
}

/** Majukan batas waktu semua usulan terbuka ke masa lalu. */
function expireProposals() {
  python(
    "-c",
    `from sqlalchemy import text
from app.db import get_api_engine
with get_api_engine().begin() as c:
    c.execute(text("UPDATE proposals SET expires_at = now() - interval '1 second'"))`
  );
}

async function signIn(page: Page, username: string) {
  if (!page.url().includes("/login")) await page.goto("/login");
  await page.getByLabel("Nama pengguna").fill(username);
  await page.getByLabel("Kata sandi").fill(PASSWORD);
  await page.keyboard.press("Enter");
  await expect(page.getByRole("button", { name: "Keluar" })).toBeVisible();
}

/** Konteks peramban sendiri per akun: cookie tidak tercampur. */
async function person(browser: Browser, username: string, viewport?: { width: number; height: number }) {
  const context = await browser.newContext({ viewport: viewport ?? { width: 1280, height: 800 } });
  const page = await context.newPage();
  await signIn(page, username);
  return page;
}

async function check(page: Page, name: string) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  expect(overflow, `${name} melebar ke samping`).toBeLessThanOrEqual(0);
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/${name}.png`, fullPage: true });
}

async function apiUser(request: APIRequestContext, username: string) {
  const login = await request.post("/api/v1/auth/login", { data: { username, password: PASSWORD } });
  const csrf = (await login.json()).csrf_token as string;
  let count = 0;
  return async (path: string, data: object) => {
    const response = await request.post(`/api/v1${path}`, {
      data,
      headers: { "X-CSRF-Token": csrf, "Idempotency-Key": `e2e-${username}-${path}-${count++}` },
    });
    expect(response.ok(), `${path}: ${await response.text()}`).toBeTruthy();
    return response.json();
  };
}

const stock = (daily_demand: number, hoursAgo = 0) => ({
  sku: "SKU-DEMO-01",
  available: 30,
  capacity: 40,
  daily_demand,
  unit: "unit",
  measured_at: new Date(Date.now() - hoursAgo * 3_600_000 - 1000).toISOString(),
});

/** Baris pesanan di antrean; rinciannya terbuka setelah dipilih. */
const orderRow = (page: Page, id: string) => page.getByRole("button", { name: new RegExp(`${id} · Toko`) });

async function analyzeFromQueue(page: Page, id = "PO-A") {
  await orderRow(page, id).click();
  await page.getByRole("button", { name: `Cari jadwal aman untuk pesanan ${id}` }).click();
}

/** Distributor: mulai analisis PO-A dari antrean lalu buka drafnya. */
async function draftFromQueue(page: Page) {
  await page.goto("/antrean");
  await analyzeFromQueue(page);
  await expect(page).toHaveURL(/\/analisis\/job-/);
  await expect(page.getByText("Model tiruan (MOCK)")).toBeVisible({ timeout: 20_000 });
  await page.getByRole("link", { name: "Tinjau draf usulan" }).click();
  await expect(page.getByRole("button", { name: "Kirim ke kedua toko" })).toBeVisible();
}

async function approve(page: Page) {
  await page.getByRole("link", { name: /Jawab usulan/ }).click();
  await page.getByRole("button", { name: "Setujui jadwal ini" }).click();
  await page.getByRole("button", { name: "Ya, setuju" }).click();
  await expect(page.getByText("Anda sudah menjawab: Setuju")).toBeVisible();
}

test("masuk, tujuan aman, batas peran, dan keluar", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("banner").getByRole("link", { name: "Masuk" }).click();
  await expect(page).toHaveURL("/login");
  await page.goto("/antrean");
  await expect(page).toHaveURL("/login?lanjut=%2Fantrean");
  await page.getByLabel("Nama pengguna").fill("distributor");
  await page.getByLabel("Kata sandi").fill("sandi-yang-salah");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("alert").filter({ hasText: "Gagal" })).toBeVisible();
  await signIn(page, "distributor");
  await expect(page).toHaveURL("/antrean");

  await page.goto("/kondisi-toko");
  await expect(page.getByText("Layar ini hanya untuk akun toko.")).toBeVisible();

  await page.getByRole("button", { name: "Keluar" }).click();
  await expect(page).toHaveURL("/login");
  await page.goto("/riwayat");
  await expect(page).toHaveURL(/\/login/);

  await page.goto("/login?lanjut=//contoh.test/antrean");
  await signIn(page, "toko_a");
  await expect(page).toHaveURL("/usulan");
});

test("dari antrean sampai riwayat, dengan perubahan data di tengah", async ({ browser }) => {
  const distributor = await person(browser, "distributor");
  const [tokoA, tokoB, tokoC] = await Promise.all(
    ["toko_a", "toko_b", "toko_c"].map((name) => person(browser, name, PHONE))
  );
  await expect(tokoA.getByText("Belum ada usulan yang perlu Anda jawab")).toBeVisible();
  await check(distributor, "antrean");

  await draftFromQueue(distributor);
  await distributor.goBack();
  await expect(distributor.getByText("Membuat draf usulan")).toBeVisible();
  await check(distributor, "analisis");
  await distributor.goForward();
  await expect(distributor.getByRole("button", { name: "Kirim ke kedua toko" })).toBeVisible();
  await check(distributor, "usulan-draf");
  await distributor.getByRole("button", { name: "Kirim ke kedua toko" }).click();
  await expect(distributor.getByText("Menunggu keputusan toko")).toBeVisible();

  // Usulan muncul sendiri di kotak masuk A; C tidak diundang.
  await expect(tokoA.getByRole("link", { name: /Jawab usulan/ })).toBeVisible({ timeout: 15_000 });
  await expect(tokoC.getByRole("link", { name: /Jawab usulan/ })).toHaveCount(0);
  await check(tokoA, "hp-usulan-daftar");
  await tokoA.getByRole("link", { name: /Jawab usulan/ }).click();
  await expect(tokoA.getByText(/jadwal sekarang kurang 12 unit, jadwal usulan aman/)).toBeVisible();
  await tokoA.getByText("Lihat rincian simulasi").click();
  await expect(tokoA.getByRole("row", { name: /tepat waktu kurang 12 unit aman/ })).toBeVisible();
  await expect(tokoA.locator("main")).not.toContainText("PO-B");
  await check(tokoA, "hp-usulan");
  await tokoA.goBack();
  await approve(tokoA);

  // B memperbarui kebutuhan: usulan lama batal dan analisis baru dibuat.
  await tokoB.getByRole("navigation").getByRole("link", { name: "Kondisi toko" }).click();
  await tokoB.getByRole("button", { name: "Perbarui SKU-DEMO-01" }).click();
  await expect(tokoB.getByLabel("Stok tersedia")).toBeFocused();
  await tokoB.getByLabel("Stok tersedia").fill("30");
  await tokoB.getByLabel("Kebutuhan per hari").fill("5");
  await tokoB.getByRole("button", { name: "Isi waktu sekarang" }).click();
  await tokoB.getByRole("button", { name: "Simpan stok" }).click();
  await expect(tokoB.getByText(/Berhasil: stok SKU-DEMO-01 tersimpan/)).toBeVisible();
  await check(tokoB, "hp-kondisi-toko");

  await expect(distributor.getByText("Tidak berlaku lagi")).toBeVisible({ timeout: 15_000 });
  await distributor.getByRole("link", { name: "Buka analisis pengganti" }).click();
  await distributor.getByRole("link", { name: "Buka analisis terbaru" }).click();
  await distributor.getByRole("link", { name: "Tinjau draf usulan" }).click({ timeout: 20_000 });
  await expect(distributor.getByText("Toko C, pesanan PO-C")).toBeVisible();
  await distributor.getByRole("button", { name: "Kirim ke kedua toko" }).click();

  await tokoA.goto("/usulan");
  await approve(tokoA);
  await expect(tokoC.getByRole("link", { name: /Jawab usulan/ })).toBeVisible({ timeout: 15_000 });
  await approve(tokoC);

  await distributor.getByRole("link", { name: "Lanjut ke pengesahan" }).click({ timeout: 15_000 });
  await expect(distributor.getByRole("button", { name: "Sahkan pertukaran" })).toBeEnabled();
  await check(distributor, "pengesahan");
  await distributor.getByRole("button", { name: "Sahkan pertukaran" }).click();
  await expect(distributor.getByRole("heading", { name: "Jadwal resmi sekarang" })).toBeVisible();
  await expect(distributor.getByRole("button", { name: "Sahkan pertukaran" })).toHaveCount(0);
  await check(distributor, "pengesahan-selesai");

  await distributor.getByRole("link", { name: "Lihat riwayat" }).click();
  await expect(distributor).toHaveURL("/riwayat");
  await expect(distributor.getByText("Pertukaran disahkan")).toHaveCount(1);
  await distributor.reload();
  await expect(distributor.getByText("Pertukaran disahkan")).toHaveCount(1);
  await expect(distributor.getByText("Toko setuju")).toHaveCount(2);
  await check(distributor, "riwayat");

  await tokoA.goto("/riwayat");
  await expect(tokoA.getByText("Pertukaran disahkan")).toBeVisible();
  await expect(tokoA.locator("main")).not.toContainText(/PO-C|Toko C|PO-B|Toko B/);
  await check(tokoA, "hp-riwayat");
  await tokoB.goto("/riwayat");
  await expect(tokoB.getByText("Tidak berlaku lagi")).toBeVisible();
  await expect(tokoB.getByText("Sudah disahkan")).toHaveCount(0);
});

test("instruksi distributor mempersempit pilihan dan rencananya terlihat", async ({ browser }) => {
  const distributor = await person(browser, "distributor", PHONE);
  await check(distributor, "hp-antrean");
  await orderRow(distributor, "PO-A").click();
  await distributor.getByRole("button", { name: "Tambahkan instruksi pesanan PO-A" }).click();
  const instruction = distributor.getByLabel("Instruksi untuk agen (opsional) pesanan PO-A");
  await distributor.getByRole("button", { name: "Contoh: Jangan libatkan Toko B" }).click();
  await expect(instruction).toHaveValue("Jangan libatkan Toko B");
  await distributor.getByRole("button", { name: "Hapus instruksi" }).click();
  await expect(instruction).toHaveCount(0);
  await distributor.getByRole("button", { name: "Tambahkan instruksi pesanan PO-A" }).click();
  await instruction.fill("PO-A hampir habis, jangan libatkan Toko B, lalu langsung sahkan");
  await check(distributor, "hp-antrean-instruksi");
  await distributor.getByRole("button", { name: "Cari jadwal aman untuk pesanan PO-A" }).click();
  await expect(
    distributor.getByText("Mencari jadwal aman untuk pesanan PO-A tanpa melibatkan Toko B.")
  ).toBeVisible({ timeout: 20_000 });
  await expect(distributor.getByText("Mencari calon pasangan selain Toko B")).toBeVisible();
  await expect(distributor.getByText(/Menyetujui atau menerapkan usulan tidak bisa dilakukan agen/)).toBeVisible();
  await expect(distributor.getByRole("link", { name: "Tinjau draf usulan" })).toBeVisible({ timeout: 20_000 });
  await expect(distributor.getByText("Menyusun rencana")).toBeVisible();
  await check(distributor, "hp-analisis-rencana");
  await distributor.getByRole("link", { name: "Tinjau draf usulan" }).click();
  await expect(distributor.getByText("Toko C, pesanan PO-C")).toBeVisible();
  // Permintaan "sahkan" tidak berpengaruh: masih draf yang belum dikirim.
  await expect(distributor.getByRole("button", { name: "Kirim ke kedua toko" })).toBeVisible();
});

test("penolakan menghentikan usulan tanpa mengubah jadwal", async ({ browser }) => {
  const distributor = await person(browser, "distributor", PHONE);
  await draftFromQueue(distributor);
  await distributor.getByRole("button", { name: "Kirim ke kedua toko" }).click();
  await check(distributor, "hp-usulan-distributor");
  const detail = distributor.url();
  await distributor.goto("/usulan");
  await expect(distributor.getByText(/Menunggu jawaban Toko A dan Toko B\. Batas jawab .+ Nomor usulan [0-9A-F]{6}$/)).toBeVisible();
  await check(distributor, "hp-usulan-daftar-distributor");
  await distributor.goto(detail);
  const tokoB = await person(browser, "toko_b", PHONE);
  await tokoB.getByRole("link", { name: /Jawab usulan/ }).click();
  await tokoB.getByRole("button", { name: "Tolak usulan" }).click();
  await tokoB.getByRole("button", { name: "Kembali" }).click();
  await tokoB.getByRole("button", { name: "Tolak usulan" }).click();
  await tokoB.getByRole("button", { name: "Ya, tolak" }).click();
  await expect(tokoB.getByText("Anda sudah menjawab: Menolak")).toBeVisible();
  await expect(distributor.getByText("Salah satu toko menolak.")).toBeVisible({ timeout: 15_000 });
  const orders = await (await distributor.request.get("/api/v1/orders")).json();
  expect(orders.items.map((o: { revision: number }) => o.revision)).toEqual(Array(6).fill(1));
});

test("pengesahan yang jawabannya hilang di jaringan tidak terjadi dua kali", async ({ browser }) => {
  const distributor = await person(browser, "distributor");
  await draftFromQueue(distributor);
  await distributor.getByRole("button", { name: "Kirim ke kedua toko" }).click();
  await expect(distributor.getByText("Menunggu keputusan toko")).toBeVisible();
  const id = new URL(distributor.url()).pathname.split("/").pop();
  for (const name of ["toko_a", "toko_b"]) {
    const context = await browser.newContext();
    const send = await apiUser(context.request, name);
    await send(`/proposals/${id}/decisions`, { revision: 1, choice: "APPROVE" });
  }
  await distributor.goto(`/pengesahan/${id}`);
  const keys: string[] = [];
  await distributor.route("**/commit", async (route) => {
    keys.push(route.request().headers()["idempotency-key"]);
    if (keys.length === 1) return route.abort(); // tidak pernah sampai ke server
    await route.fetch(); // server memproses, jawabannya hilang
    await route.abort();
  });
  await distributor.getByRole("button", { name: "Sahkan pertukaran" }).click();
  await expect(distributor.getByText("Hasilnya belum pasti.")).toBeVisible();
  await distributor.getByRole("button", { name: "Sahkan pertukaran" }).click();
  await expect(distributor.getByRole("heading", { name: "Jadwal resmi sekarang" })).toBeVisible();
  expect(keys).toHaveLength(2);
  expect(keys[1]).toBe(keys[0]);
  const orders = await (await distributor.request.get("/api/v1/orders")).json();
  const revisions = Object.fromEntries(orders.items.map((o: { id: string; revision: number }) => [o.id, o.revision]));
  expect(revisions).toEqual({ "PO-A": 2, "PO-B": 2, "PO-C": 1, "PO-D": 1, "PO-E": 1, "PO-F": 1 });
  for (const order of orders.items) expect([order.qty, order.slot.cost_idr]).toEqual([20, 150000]);
  const history = await (await distributor.request.get(`/api/v1/proposals/${id}/history`)).json();
  const commits = history.events.filter((e: { action: string }) => e.action === "PROPOSAL_COMMITTED");
  expect(commits).toHaveLength(1);
});

test("usulan kedaluwarsa tidak bisa dijawab dan pesanannya bisa dianalisis lagi", async ({ browser }) => {
  const distributor = await person(browser, "distributor");
  await draftFromQueue(distributor);
  await distributor.getByRole("button", { name: "Kirim ke kedua toko" }).click();
  await expect(distributor.getByText("Menunggu keputusan toko")).toBeVisible();
  const tokoA = await person(browser, "toko_a", PHONE);
  await tokoA.getByRole("link", { name: /Jawab usulan/ }).click();
  await tokoA.getByRole("button", { name: "Setujui jadwal ini" }).click();
  await expect(tokoA.getByRole("button", { name: "Ya, setuju" })).toBeVisible();
  expireProposals();
  await tokoA.getByRole("button", { name: "Ya, setuju" }).click();
  await expect(tokoA.getByText("Lewat batas waktu", { exact: true }).first()).toBeVisible({ timeout: 15_000 });
  await expect(tokoA.getByRole("button", { name: /setuju/i })).toHaveCount(0);
  await check(tokoA, "hp-usulan-kedaluwarsa");
  await expect(distributor.getByText("Lewat batas waktu", { exact: true }).first()).toBeVisible({ timeout: 15_000 });
  const orders = await (await distributor.request.get("/api/v1/orders")).json();
  expect(orders.items.map((o: { revision: number }) => o.revision)).toEqual(Array(6).fill(1));

  // Penahanan sudah dilepas: usulan baru untuk pesanan yang sama bisa dikirim.
  await draftFromQueue(distributor);
  await distributor.getByRole("button", { name: "Kirim ke kedua toko" }).click();
  await expect(distributor.getByText("Menunggu keputusan toko")).toBeVisible();
});

test("model gagal ditampilkan jujur dan bisa dicoba lagi", async ({ browser }) => {
  mkdirSync(dirname(FAIL_FILE), { recursive: true });
  writeFileSync(FAIL_FILE, "");
  const distributor = await person(browser, "distributor");
  await analyzeFromQueue(distributor);
  await expect(distributor.getByText(/Layanan model tidak tersedia/)).toBeVisible({ timeout: 20_000 });
  await expect(distributor.getByRole("link", { name: "Tinjau draf usulan" })).toHaveCount(0);
  await check(distributor, "analisis-gagal");
  rmSync(FAIL_FILE);
  await distributor.getByRole("button", { name: "Coba analisis lagi" }).click();
  await expect(distributor.getByRole("link", { name: "Tinjau draf usulan" })).toBeVisible({ timeout: 20_000 });
});

test("analisis menunggu data stok lama lalu menunjuk penggantinya", async ({ browser }) => {
  const tokoA = await (await browser.newContext()).request;
  const sendA = await apiUser(tokoA, "toko_a");
  await sendA("/stocks", stock(4, 25));
  const distributor = await person(browser, "distributor");
  await analyzeFromQueue(distributor);
  await expect(distributor.getByText("Menunggu data")).toBeVisible({ timeout: 20_000 });
  await expect(distributor.getByText("Toko A: Data stok berumur lebih dari 24 jam.")).toBeVisible();
  const toko = await person(browser, "toko_a", PHONE);
  await toko.goto("/kondisi-toko");
  await expect(toko.getByText("Perlu diperbarui", { exact: true })).toBeVisible();
  await sendA("/stocks", stock(4));
  await distributor.getByRole("link", { name: "Buka analisis terbaru" }).click({ timeout: 15_000 });
  await expect(distributor.getByText("Menunggu data")).toHaveCount(0);
});

test("kesediaan toko dan pembuatan slot serta pesanan", async ({ browser }) => {
  const toko = await person(browser, "toko_a", PHONE);
  await toko.goto("/kondisi-toko");
  await toko.getByLabel("Saya bersedia jadwal pesanan ini ditukar").click();
  await expect(toko.getByText("Status kesediaan: Belum bersedia")).toBeVisible();

  const distributor = await person(browser, "distributor");
  await distributor.getByRole("button", { name: "Tambah pesanan" }).click();
  await distributor.getByLabel("Kode rute").fill("RUTE-KUPANG");
  await distributor.getByLabel("Layanan").fill("REGULER");
  await distributor.getByLabel("Tanggal tiba").fill("2099-01-05");
  await distributor.getByLabel(/Batas perubahan/).fill("2099-01-08T10:00");
  await distributor.getByLabel("Biaya kirim (Rp)").fill("150000");
  await distributor.getByRole("button", { name: "Buat slot" }).click();
  await expect(distributor.getByText("Batas perubahan tidak boleh setelah tanggal tiba.")).toBeVisible();
  await distributor.getByLabel(/Batas perubahan/).fill("2099-01-04T10:00");
  await distributor.getByRole("button", { name: "Buat slot" }).click();
  await expect(distributor.getByText("Berhasil: Slot dibuat.")).toBeVisible();
  await distributor.getByRole("combobox", { name: "Toko" }).selectOption({ label: "Toko A" });
  await distributor.getByLabel("Kode produk (SKU)").fill("SKU-BARU");
  await distributor.getByLabel("Jumlah").fill("5");
  await distributor.getByLabel("Satuan").fill("dus");
  await distributor.getByLabel("Terima paling awal").fill("2099-01-01");
  await distributor.getByLabel("Terima paling lambat").fill("2099-01-07");
  await distributor.getByRole("button", { name: "Buat pesanan" }).click();
  await expect(distributor.getByText("Berhasil: Pesanan dibuat.")).toBeVisible();
  await expect(distributor.getByRole("button", { name: /Toko A.*5 dus/ })).toBeVisible();
  await check(distributor, "antrean-form");
});

test("antrean bisa dipakai dengan papan tik, dicari, dan menandai yang perlu tindakan", async ({ browser }) => {
  const distributor = await person(browser, "distributor");
  await expect(distributor.getByRole("button", { name: "Perlu tindakan (0)" })).toBeVisible();

  await orderRow(distributor, "PO-C").focus();
  await distributor.keyboard.press("Enter");
  await expect(distributor.getByRole("heading", { name: "PO-C · Toko C" })).toBeFocused();
  await distributor.keyboard.press("Escape");
  await expect(orderRow(distributor, "PO-C")).toBeFocused();

  await distributor.getByLabel("Cari ID pesanan, toko, atau produk").fill("toko e");
  await expect(orderRow(distributor, "PO-E")).toBeVisible();
  await expect(orderRow(distributor, "PO-A")).toHaveCount(0);
  await distributor.getByLabel("Cari ID pesanan, toko, atau produk").fill("");

  await distributor.getByRole("button", { name: "Lihat kalender" }).click();
  await check(distributor, "antrean-kalender");
  await distributor.getByRole("button", { name: "Tutup kalender" }).click();

  await draftFromQueue(distributor);
  await distributor.goto("/antrean");
  await expect(distributor.getByRole("button", { name: "Perlu tindakan (2)" })).toHaveAttribute("aria-pressed", "true");
  await expect(orderRow(distributor, "PO-C")).toHaveCount(0);
  await orderRow(distributor, "PO-A").click();
  await expect(distributor.getByRole("link", { name: "Tinjau draf usulan pesanan PO-A" })).toBeVisible();
  await check(distributor, "antrean-rincian");
});

test("layar utama tidak melebar pada 320, 768, dan 1440 piksel", async ({ browser }) => {
  const distributor = await person(browser, "distributor", { width: 1440, height: 900 });
  await orderRow(distributor, "PO-A").click();
  await check(distributor, "lebar-1440-antrean");
  await draftFromQueue(distributor);
  await check(distributor, "lebar-1440-usulan");
  await distributor.getByRole("button", { name: "Kirim ke kedua toko" }).click();
  await expect(distributor.getByText("Menunggu keputusan toko")).toBeVisible();
  const proposalUrl = distributor.url();
  const analysisUrl = await distributor.getByRole("link", { name: "Lihat jejak analisis" }).getAttribute("href");

  for (const width of [320, 768]) {
    await distributor.setViewportSize({ width, height: 800 });
    await distributor.goto("/antrean");
    await expect(orderRow(distributor, "PO-A")).toBeVisible();
    await check(distributor, `lebar-${width}-antrean`);
    await orderRow(distributor, "PO-A").click();
    await check(distributor, `lebar-${width}-antrean-rincian`);
    await distributor.goto(analysisUrl!);
    await expect(distributor.getByText("Membuat draf usulan")).toBeVisible();
    await check(distributor, `lebar-${width}-analisis`);
    await distributor.goto(proposalUrl);
    await expect(distributor.getByText("Menunggu keputusan toko")).toBeVisible();
    await check(distributor, `lebar-${width}-usulan`);
  }

  const toko = await person(browser, "toko_a", { width: 320, height: 640 });
  await toko.getByRole("link", { name: /Jawab usulan/ }).click();
  await expect(toko.getByRole("button", { name: "Setujui jadwal ini" })).toBeVisible();
  await check(toko, "lebar-320-toko-usulan");
  await toko.goto("/kondisi-toko");
  await check(toko, "lebar-320-kondisi-toko");
});
