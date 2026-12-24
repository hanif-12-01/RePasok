# Setup Lokal dan Langkah Verifikasi — RePasok

*Sebelumnya bernama **TukarGiliran**.* Repositori: `https://github.com/hanif-12-01/RePasok`.

## Kondisi Lingkungan Saat Setup Awal Dibuat

Pengecekan versi CLI lokal (tanpa instalasi/unduhan apa pun):
- `git`: `2.50.1.windows.1`
- `python`: `3.13.5` *(target Draf Teknis 0.1: Python `3.12`)*
- `node`: `v24.18.0` *(target Draf Teknis 0.1: Node.js `22`)*
- `npm`: `11.16.0`
- `docker`: `29.6.1`

> Belum ada dependensi Python/Node yang diinstal, belum ada image Docker yang diunduh/dibangun, belum ada berkas `.env` berisi kredensial nyata, dan belum ada koneksi ke PostgreSQL atau Gemini API.

## A. Verifikasi yang Aman Dijalankan Sekarang (Tanpa Instalasi & Tanpa Kredensial)

Jalankan dari akar repositori:

1. **Cek sintaks seluruh berkas Python (API, domain, agent, migrations, tests):**
   ```powershell
   Get-ChildItem -Path apps/api -Recurse -Filter *.py | ForEach-Object { python -m py_compile $_.FullName; if ($LASTEXITCODE -ne 0) { exit 1 } }
   ```
2. **Cek kontrak Python murni (stdlib `unittest`, tanpa pytest/FastAPI/SQLAlchemy):**
   ```powershell
   python -m unittest discover -s apps/api/tests/unit -p "test_scaffold_contracts.py" -v
   ```
3. **Validasi berkas JSON (`package.json`, `tsconfig.json`):**
   ```powershell
   node -e "for (const p of ['apps/web/package.json','apps/web/tsconfig.json']) { JSON.parse(require('fs').readFileSync(p,'utf8')); console.log('OK:', p); }"
   ```
4. **Validasi struktur `compose.yaml` menggunakan `.env.example` (tidak mengunduh image atau menjalankan container):**
   ```powershell
   docker compose --env-file .env.example config --quiet
   ```
5. **Audit tidak adanya kredensial nyata atau file `.env` yang tidak sengaja terbuat:**
   ```powershell
   Test-Path .env
   ```
   (Harus mengembalikan `False` sebelum pengguna membuat `.env` lokal sendiri.)

## B. Kontrak Perintah Lokal yang Dituju (Setelah Tim Mengizinkan Instalasi & Implementasi)

Sesuai Draf Teknis 0.1 hlm. 11:

```bash
# 1. Salin konfigurasi contoh lalu isi nilai lokal sendiri (jangan commit .env)
cp .env.example .env

# 2. Bangun image lokal & jalankan PostgreSQL
docker compose build
docker compose up -d db

# 3. Jalankan migrasi skema (setelah model & migrasi final ditinjau)
docker compose run --rm api alembic upgrade head

# 4. Seed data demo (hanya jika ALLOW_DEMO_SEED=true dan APP_ENV=local/demo)
docker compose run --rm api python -m app.seed_demo

# 5. Jalankan api, worker, dan web
docker compose up -d api worker web

# 6. Jalankan seluruh paket uji Python
docker compose run --rm api pytest -q
```

**Catatan penting:** pada tahap kerangka awal ini:
- Langkah `alembic upgrade head` **belum diuji** terhadap PostgreSQL 17.
- Langkah `python -m app.seed_demo` akan berhenti dengan `RuntimeError` jika `ALLOW_DEMO_SEED != true`, atau `NotImplementedError` jika diaktifkan karena data demo belum diimplementasikan.
- `pytest -q` menjalankan uji domain termasuk 192 skenario acuan, dan melewati (skip) matriks integrasi karena implementasinya belum ada.
- Jangan lupa mengunci versi dependensi (`requirements.lock`/`uv.lock` dan `package-lock.json`) setelah pengujian instalasi pertama berhasil, serta menguji ketersediaan `GEMINI_MODEL`.
