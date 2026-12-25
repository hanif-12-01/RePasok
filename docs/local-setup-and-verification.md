# Setup Lokal dan Verifikasi — RePasok

*Sebelumnya bernama **TukarGiliran**.* Repositori: `https://github.com/hanif-12-01/RePasok-GDGOC-IPB-softdev`.

Perintah dijalankan dari akar repositori kecuali disebut lain.

> ## ⚠️ `GEMINI_API_KEY` di shell mengalahkan `.env` dan `--env-file`
>
> Docker Compose mendahulukan variabel lingkungan shell. Bila komputer Anda sudah punya `GEMINI_API_KEY`, layanan `worker` memakainya — walaupun `.env` mengosongkannya — lalu **memanggil Gemini sungguhan dan memakai kuota**. Ini pernah terjadi tanpa disengaja pada 24 Desember 2026 (lihat [ai-usage-declaration.md](ai-usage-declaration.md)).
>
> Periksa dan kosongkan **sebelum** `docker compose up` atau `run ... worker`:
>
> ```powershell
> Test-Path Env:GEMINI_API_KEY      # True berarti variabel sudah ada di shell ini
> Remove-Item Env:GEMINI_API_KEY    # hanya untuk terminal ini
> ```
> ```bash
> unset GEMINI_API_KEY
> ```
>
> Untuk bekerja tanpa pekerja sama sekali: `docker compose up -d api web`. Hindari `docker compose config` tanpa `--quiet`, karena keluarannya mencetak nilai kunci.

## Status Verifikasi (26 Desember 2026)

Setelah tampilan disusun ulang dan logo dipasang, yang dijalankan ulang hanya `pytest`, `tsc`, build web, uji layar mode `UJI_ON_DEMAND=1`, dan tes landing. Baris lain adalah hasil sebelumnya.

| Pemeriksaan | Hasil |
| --- | --- |
| `pytest` dengan PostgreSQL 17 (`TEST_DATABASE_URL`) | **246 lulus, 0 dilewati** (119 unit, 127 integrasi) |
| `docker compose build` untuk `api`, `worker`, dan `web` (tahap `dev`) | Berhasil |
| `scripts/uji-operasional.sh`: alur tiga akun di Edge, API dan PostgreSQL nyata, `api` memakai role `repasok_api`, model tiruan | 8 lulus |
| `UJI_IMAGE=1 scripts/uji-operasional.sh`: alur yang sama di atas citra server, lewat `app.release`; proses bukan root, tanpa alat uji, reset demo berjalan | 8 lulus |
| Stack Compose lama: `/api/v1/ready` sebelum dan sesudah `alembic upgrade head` (0002 → 0004) | 503 `not_ready`, lalu 200 `degraded` (pekerja tidak dijalankan); `/login` web menjawab 200 |
| `UJI_ON_DEMAND=1 scripts/uji-operasional.sh`: alur yang sama tanpa proses pekerja, `api` menjalankan agen (model tiruan) saat diminta | 11 lulus (termasuk instruksi distributor, papan ketik, dan lebar 320, 768, 1440 piksel) |
| Tiruan Supabase sekali pakai: `app.release` dua kali, `seed_demo`, dan `reset_demo` dengan pemilik bukan superuser; hak `anon`/`authenticated`/`service_role` atas tabel 0; login dan satu analisis lewat PgBouncer 1.26.1 mode transaksi | Berhasil |
| Tes landing (Playwright, Edge, build produksi) | 40 lulus |
| Uji HTTP singkat ke `api` di Docker (login, daftar data, antre analisis, CSRF, peran) | Sesuai harapan (24 Desember) |
| `worker` tanpa `GEMINI_API_KEY` | Keluar dengan pesan "worker tidak dijalankan" (24 Desember) |

**Di layanan hosting (25 Desember 2026):** web dan API di Vercel dengan database Supabase; satu alur lengkap dengan `gemini-3.5-flash-lite` sampai disahkan, lalu data demo di-reset.

Jalankan uji layar dan tes landing bergantian. Saat tiga rangkaian tes berjalan bersamaan di laptop pengembang, satu tes login melewati batas 90 detik; dijalankan sendiri, tes itu lulus dalam 28 detik.

Tangkapan layar: [antrean](aplikasi/antrean-desktop.webp), [analisis](aplikasi/analisis-desktop.webp), [keputusan toko di ukuran ponsel](aplikasi/keputusan-toko-ponsel.webp), [pengesahan](aplikasi/pengesahan-desktop.webp), [landing desktop](aplikasi/landing-desktop.webp), dan [landing ukuran ponsel](aplikasi/landing-ponsel.webp).

**Belum diverifikasi:** layar operasional di ponsel fisik, Safari, dan Firefox; `worker` sebagai layanan jangka panjang; skrip init pada volume database lama; evaluasi Gemini berulang (lima instruksi baru diuji sekali masing-masing). Typecheck dan build web lolos. Tes landing dijelaskan di [landing-v3-rencana.md](landing-v3-rencana.md).

Versi yang dipakai saat verifikasi: Python 3.12 (venv `apps/api/.venv`), Docker 29.10.2, Docker Compose 5.8.1, citra `postgres:17-alpine`. Dependensi Python dikunci di `apps/api/uv.lock`; dependensi web di `apps/web/package-lock.json`.

## A. Menjalankan dengan Docker Compose

### 1. Siapkan `.env`

```bash
cp .env.example .env
```

Isi nilai lokal Anda sendiri; jangan commit `.env`.

| Variabel | Keterangan |
| --- | --- |
| `APP_ENV` | `local` (di luar `local`, cookie memakai `Secure` sehingga wajib HTTPS) |
| `ALLOW_DEMO_SEED` | `true` hanya bila ingin seed demo |
| `DEMO_PASSWORD` | Sandi akun demo, minimal 8 karakter |
| `POSTGRES_PASSWORD` dan `DATABASE_URL` | Sandinya harus sama |
| `WORKER_DB_PASSWORD` dan `WORKER_DATABASE_URL` | Sandinya harus sama; tetapkan **sebelum** volume database dibuat |
| `SESSION_SECRET` | Acak, minimal 32 karakter (wajib di luar `local`) |
| `GEMINI_API_KEY` | Kosongkan kecuali memang ingin memanggil model |

Port `5432`, `8000`, dan `3000` dibuka di host; ganti semua sandi placeholder.

### 2. Bangun, migrasi, seed, jalankan

```bash
docker compose build
docker compose up -d db
docker compose run --rm api alembic upgrade head
docker compose run --rm api python -m app.seed_demo
docker compose up -d api worker web
```

- Jalankan `worker` **setelah** migrasi: hak tabelnya berasal dari migrasi `0002`.
- Tanpa `GEMINI_API_KEY`, `worker` keluar dan dicoba ulang maksimal 5 kali (`restart: on-failure:5`). Tugas analisis tetap `QUEUED`.
- API: `http://localhost:8000/health`. Web: `http://localhost:3000` (meneruskan `/api/*` ke `API_INTERNAL_URL`).

### 3. Data demo

Seed membuat akun `distributor` dan `toko_a` sampai `toko_f` (sandi dari `DEMO_PASSWORD`), enam toko, enam slot, enam pesanan `ALLOCATED` yang sudah `opt_in`, dan stok sintetis. Seed ditolak bila `ALLOW_DEMO_SEED` bukan `true` atau `APP_ENV` bukan `local`/`demo`.

**Data demo cepat kedaluwarsa dan seed ulang tidak menggesernya:**

- batas perubahan slot: pukul 23.59 (`Asia/Makassar`) pada hari seed → setelah itu semua kandidat gugur (`CUTOFF_PASSED`);
- stok dianggap basi setelah 24 jam → analisis menjadi `WAITING_INPUT` sampai toko mengisi stok lagi.

Untuk memulai dari nol: `docker compose down -v`. **Perintah ini menghapus seluruh data database lokal.**

### 4. Volume database lama

**Setelah menarik perubahan kode, jalankan dulu** `docker compose run --rm api alembic upgrade head`. Tanpa migrasi `0003`, `worker` berhenti karena tabel tanda hidupnya belum ada.

Skrip `infra/postgres/init/01-worker-role.sh` hanya berjalan pada volume baru. Pada volume lama, setelah migrasi, beri login secara manual (belum diuji):

```bash
docker compose exec db psql -U repasok_admin -d repasok
# lalu di psql:
ALTER ROLE repasok_worker LOGIN PASSWORD '<sandi sama dengan WORKER_DB_PASSWORD>';
```

## B. Menjalankan Tes

### Di dalam container (tanpa tes integrasi)

```bash
docker compose run --rm api pytest -q
```

### Di host, termasuk tes integrasi

> **Tes integrasi menghapus seluruh skema** pada database tujuan. Nama database wajib memuat `test`. Jangan arahkan ke database pengembangan.

Siapkan PostgreSQL 17 sekali pakai, misalnya (contoh; sesuaikan bila sudah punya server):

```bash
docker run -d --name repasok-test-db -e POSTGRES_PASSWORD=<sandi-uji> -e POSTGRES_DB=repasok_test -p 127.0.0.1:55432:5432 postgres:17-alpine
```

Akun tes harus boleh membuat role (akun `postgres` bawaan citra memenuhi). Lalu dari `apps/api`:

```powershell
uv sync --locked --extra dev   # bila venv belum ada (langkah ini tidak diulang dalam verifikasi)
$env:TEST_DATABASE_URL = 'postgresql+psycopg://postgres:<sandi-uji>@127.0.0.1:55432/repasok_test'
.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
```

Tes agen memakai klien model tiruan (`MOCK`), tidak memanggil Gemini.

### Alur tiga akun di peramban

```bash
bash scripts/uji-operasional.sh
```

Skrip membuat PostgreSQL sekali pakai, menjalankan API, web, dan `tests/mock_worker.py`, lalu menguji alur distributor serta toko A, B, dan C dengan Playwright. Semuanya dihentikan saat selesai, dan Gemini tidak dipanggil. `UJI_ON_DEMAND=1` menguji alur yang sama tanpa proses pekerja (mode [Vercel + Supabase](deploy-vercel.md)); `UJI_IMAGE=1` memakai citra server.

- Prasyarat: Docker, `apps/api/.venv`, `apps/web/node_modules`, dan Chromium Playwright (atau `PLAYWRIGHT_CHANNEL=msedge`).
- Port 3110, 8010, dan 55440 harus kosong. Di Windows, jalankan dari Git Bash.
- Tanpa skrip ini, `operasional.spec.ts` dilewati.

### Mencoba layar secara manual tanpa Gemini

`tests/mock_worker.py` menggantikan `worker` dan hanya mau berjalan pada `APP_ENV=local`. Dari `apps/api`, dengan `WORKER_DATABASE_URL` yang mengarah ke database lokal:

```powershell
.venv\Scripts\python.exe -m tests.mock_worker
```

Semua hasilnya berlabel `MOCK` di layar.

## C. Pemeriksaan Cepat Tanpa Instalasi

1. Sintaks seluruh berkas Python:
   ```powershell
   Get-ChildItem -Path apps/api -Recurse -Filter *.py | Where-Object FullName -notmatch '\\\.venv\\' | ForEach-Object { python -m py_compile $_.FullName; if ($LASTEXITCODE -ne 0) { exit 1 } }
   ```
2. Kontrak Python murni (stdlib `unittest`):
   ```powershell
   python -m unittest discover -s apps/api/tests/unit -p "test_scaffold_contracts.py" -v
   ```
3. Struktur `compose.yaml`:
   ```powershell
   docker compose --env-file .env.example config --quiet
   ```
