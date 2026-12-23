<p align="center"><img src="docs/assets/RePasok-logo-GPT.png" alt="Logo RePasok" width="400" /></p>

# RePasok — Setup Awal Repositori

Kerangka awal proyek **RePasok** *(sebelumnya TukarGiliran)* untuk **GDGoC IPB Software Development Tech League 2026**, disusun berdasarkan laporan sumber **TukarGiliran / Draf Teknis 0.1** (23 Desember 2026).

Repositori target: `https://github.com/hanif-12-01/RePasok`

> **Status: Setup Awal (Scaffold Only)**
> Aplikasi **belum** diimplementasikan dan **belum** dijalankan/diinstal dependensinya. Endpoint `/api/v1/*` mengembalikan `501 Not Implemented`, fungsi simulasi/agen melempar `NotImplementedError`, migrasi database masih berupa draf belum dieksekusi, dan halaman web hanya menampilkan kerangka layar beserta catatan fitur rencana.

## Tujuan Produk (Versi Pertama)

Menukar dua jadwal penerimaan barang antar toko tanpa menyebabkan kekurangan stok atau kelebihan kapasitas rak di salah satu toko. Distributor mengendalikan alokasi sebelum label pengiriman dibuat; kedua toko memutuskan sendiri apakah bersedia menerima tanggal baru.

## Struktur Repositori

Mengikuti tata letak pada Draf Teknis 0.1 (hlm. 3 dan 11):

```text
.
├── .env.example                 # Template variabel lingkungan (tanpa rahasia nyata)
├── .gitignore
├── compose.yaml                 # Layanan lokal: db, api, worker, web
├── infra/postgres/init/         # Catatan rancangan role DB least-privilege
├── docs/                        # Dokumentasi arsitektur, kontrak, asumsi, dan verifikasi
└── apps/
    ├── api/                     # Python (target 3.12), FastAPI, Pydantic 2
    │   ├── Dockerfile           # Dipakai bersama oleh layanan `api` dan `worker`
    │   ├── pyproject.toml       # Target dependensi (belum dikunci/diinstal)
    │   ├── alembic.ini
    │   ├── app/
    │   │   ├── main.py          # Entrypoint FastAPI + endpoint /health + router /api/v1
    │   │   ├── config.py        # Konfigurasi berbasis env (stdlib)
    │   │   ├── db.py            # Kerangka engine/session SQLAlchemy (belum terhubung)
    │   │   ├── seed_demo.py     # Kerangka `python -m app.seed_demo` (dibatasi demo)
    │   │   ├── api/             # Router /api/v1, error handler, kerangka sesi & CSRF
    │   │   ├── models/          # Draf model SQLAlchemy (tabel hlm. 7)
    │   │   ├── schemas/         # Kontrak Pydantic v2 (hlm. 7–8)
    │   │   ├── services/        # Kerangka idempotency & alur pengesahan/transaksi
    │   │   ├── domain/          # Kerangka fungsi Python murni (simulasi 7 hari, saring, urut)
    │   │   └── agent/           # Kerangka worker Python + 7 alat Gemini (eksekusi manual)
    │   ├── migrations/          # Kerangka Alembic + draf revisi 0001_initial_schema.py
    │   └── tests/               # Kerangka pytest (unit & integrasi; belum berisi fixture resmi)
    └── web/                     # Next.js (target 16), TypeScript, Node.js (target 22)
        ├── Dockerfile
        ├── package.json         # Target dependensi (belum dikunci/diinstal)
        ├── playwright.config.ts # Kerangka E2E Playwright
        ├── src/app/             # Kerangka 6 layar pengguna (hlm. 2)
        ├── src/components/      # AppShell dan StatusBadge berbasis teks
        ├── src/lib/             # Klien API tipis dan tipe kontrak
        └── e2e/                 # Kerangka tes Playwright
```

## Dokumentasi Utama

- [docs/architecture.md](docs/architecture.md) — Batas arsitektur, pemisahan hak akses `api` vs `worker`, dan peta komponen.
- [docs/api-contract.md](docs/api-contract.md) — Daftar kontrak `/api/v1`, kebijakan `Idempotency-Key`, dan format kesalahan.
- [docs/data-model.md](docs/data-model.md) — Entitas PostgreSQL minimum, aturan versi input, dan siklus status usulan.
- [docs/agent-and-simulation.md](docs/agent-and-simulation.md) — Kontrak 7 alat agen, batas penghentian, konvensi simulasi 7 hari, dan status berkas uji.
- [docs/assumptions-and-open-questions.md](docs/assumptions-and-open-questions.md) — Asumsi bisnis/teknis yang **wajib** divalidasi sebelum implementasi inti.
- [docs/local-setup-and-verification.md](docs/local-setup-and-verification.md) — Kontrak perintah lokal yang dituju dan verifikasi tanpa instalasi.
- [docs/ai-usage-declaration.md](docs/ai-usage-declaration.md) — Catatan draf deklarasi penggunaan AI sesuai ketentuan lomba.

## Hal yang Sengaja Belum Dilakukan pada Tahap Ini

- Belum menjalankan instalasi/unduhan paket (`npm install`, `pip install`, `docker compose build/up`).
- Belum mengisi kredensial (`GEMINI_API_KEY`, kata sandi DB, `SESSION_SECRET`).
- Belum menyertakan berkas pendamping `TukarGiliran-Uji-Stok.json` (belum tersedia di repositori).
- Belum menjalankan migrasi PostgreSQL, seed demo, atau integrasi langsung ke Gemini API.
- Belum melakukan commit/push ke GitHub.

## Target Antarmuka Perintah Lokal (Setelah Dependensi & Implementasi Siap)

Sesuai Draf Teknis 0.1 hlm. 11 (belum akan lulus penuh pada tahap kerangka ini):

```bash
docker compose build
docker compose up -d db
docker compose run --rm api alembic upgrade head
docker compose run --rm api python -m app.seed_demo
docker compose up -d api worker web
docker compose run --rm api pytest -q
```

Rincian kondisi saat ini dan langkah pengecekan yang aman sekarang ada di [docs/local-setup-and-verification.md](docs/local-setup-and-verification.md).
