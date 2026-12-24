<p align="center"><img src="docs/assets/RePasok-logo-GPT.png" alt="Logo RePasok" width="400" /></p>

# RePasok

Proyek **RePasok** *(sebelumnya TukarGiliran)* untuk **GDGoC IPB Software Development Tech League 2026**, disusun berdasarkan laporan sumber **TukarGiliran / Draf Teknis 0.1** (23 Desember 2026).

Repositori target: `https://github.com/hanif-12-01/RePasok`

> **Status per 24 Desember 2026: fondasi MVP — alur pertukaran belum utuh**
>
> - **Ada:** autentikasi, stok, slot, toko, pesanan, antrean analisis, simulasi 7 hari, pekerja agen yang menghasilkan draf usulan, serta klien API dan tipe untuk web.
> - **UI belum dikerjakan:** layar di `apps/web` masih kerangka; desain dan isinya dibuat tim.
> - **Terverifikasi:** `pytest` pada PostgreSQL 17 — **163 lulus, 7 dilewati**. Di Docker Compose: build, database, migrasi, seed, dan `api`.
> - **Belum dibuat:** publikasi usulan, keputusan toko, pengesahan pertukaran, dan riwayat (endpoint `/api/v1/proposals/*` mengembalikan `501`).
> - **Belum diuji:** layanan Compose `web` dan `worker` jangka panjang, perangkat fisik, dan **belum ada evaluasi Gemini langsung yang disengaja**.

## Tujuan Produk (Versi Pertama)

Menukar dua jadwal penerimaan barang antar toko tanpa menyebabkan kekurangan stok atau kelebihan kapasitas rak di salah satu toko. Distributor mengendalikan alokasi sebelum label pengiriman dibuat; kedua toko memutuskan sendiri apakah bersedia menerima tanggal baru.

## Struktur Repositori

Mengikuti tata letak pada Draf Teknis 0.1 (hlm. 3 dan 11):

```text
.
├── .env.example                 # Template variabel lingkungan (tanpa rahasia nyata)
├── compose.yaml                 # Layanan lokal: db, api, worker, web
├── infra/postgres/init/         # Login role least-privilege pekerja
├── docs/                        # Arsitektur, kontrak, asumsi, verifikasi, deklarasi AI
└── apps/
    ├── api/                     # Python 3.12, FastAPI, Pydantic 2 (dikunci di uv.lock)
    │   ├── app/
    │   │   ├── api/             # Router /api/v1, sesi, CSRF, error
    │   │   ├── models/          # Model SQLAlchemy
    │   │   ├── schemas/         # Kontrak Pydantic
    │   │   ├── services/        # Autentikasi, idempotency, perubahan data
    │   │   ├── domain/          # Simulasi 7 hari, kelayakan, peringkat
    │   │   └── agent/           # Pekerja dan 7 alat agen (Gemini)
    │   ├── migrations/          # Alembic 0001 dan 0002
    │   └── tests/               # pytest: unit dan integrasi PostgreSQL
    └── web/                     # Next.js 16, TypeScript, Node.js 22
        ├── src/app/             # Kerangka layar (UI belum dikerjakan)
        ├── src/components/      # AppShell dan StatusBadge
        ├── src/lib/             # Klien API dan tipe
        └── e2e/                 # Playwright (masih kerangka, dilewati)
```

## Dokumentasi Utama

- [docs/architecture.md](docs/architecture.md) — Batas arsitektur, pemisahan hak akses `api` vs `worker`, dan peta komponen.
- [docs/api-contract.md](docs/api-contract.md) — Daftar kontrak `/api/v1`, kebijakan `Idempotency-Key`, dan format kesalahan.
- [docs/data-model.md](docs/data-model.md) — Entitas PostgreSQL minimum, aturan versi input, dan siklus status usulan.
- [docs/agent-and-simulation.md](docs/agent-and-simulation.md) — Kontrak 7 alat agen, batas penghentian, konvensi simulasi 7 hari, dan status berkas uji.
- [docs/assumptions-and-open-questions.md](docs/assumptions-and-open-questions.md) — Asumsi bisnis/teknis yang **wajib** divalidasi sebelum implementasi inti.
- [docs/local-setup-and-verification.md](docs/local-setup-and-verification.md) — Kontrak perintah lokal yang dituju dan verifikasi tanpa instalasi.
- [docs/ai-usage-declaration.md](docs/ai-usage-declaration.md) — Catatan draf deklarasi penggunaan AI sesuai ketentuan lomba.

## Menjalankan Secara Lokal

> ⚠️ **`GEMINI_API_KEY` di shell mengalahkan `.env` dan `--env-file`.** Bila variabel itu sudah ada di komputer Anda, `worker` akan memanggil Gemini sungguhan dan memakai kuota. Kosongkan dulu (PowerShell: `Remove-Item Env:GEMINI_API_KEY`; bash: `unset GEMINI_API_KEY`), atau jalankan tanpa pekerja: `docker compose up -d api web`.

1. Salin `.env.example` menjadi `.env`, ganti semua sandi placeholder, lalu untuk data demo isi `APP_ENV=local`, `ALLOW_DEMO_SEED=true`, dan `DEMO_PASSWORD` (minimal 8 karakter). Jangan commit `.env`.
2. Jalankan:

```bash
docker compose build
docker compose up -d db
docker compose run --rm api alembic upgrade head
docker compose run --rm api python -m app.seed_demo
docker compose up -d api worker web
```

3. API ada di `http://localhost:8000` (dokumentasi interaktif di `/docs`). Akun demo: `distributor`, `toko_a`, `toko_b`, `toko_c`. Halaman masuk di web belum dibuat.
4. Tes (tanpa `TEST_DATABASE_URL`, tes integrasi dilewati):

```bash
docker compose run --rm api pytest -q
```

Sandi role pekerja hanya diterapkan saat volume database pertama kali dibuat, dan data demo tidak bergeser bila seed dijalankan ulang di hari lain. Rincian, cara menjalankan tes integrasi, dan batas verifikasi ada di [docs/local-setup-and-verification.md](docs/local-setup-and-verification.md).
