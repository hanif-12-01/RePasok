# Memasang RePasok di Server

Untuk pemasangan gratis tanpa proses pekerja, lihat [Vercel + Supabase](deploy-vercel.md). Panduan ini tidak terikat pada satu penyedia. **Belum ada yang di-deploy** dan panduan ini belum dicoba di layanan hosting mana pun; citranya diuji di komputer pengembang dengan `UJI_IMAGE=1 bash scripts/uji-operasional.sh`.

## Bagian yang dijalankan

| Bagian | Citra | Perintah | Jumlah |
| --- | --- | --- | --- |
| `db` | PostgreSQL 17 | - | 1, data persisten |
| `release` | `apps/api` | `python -m app.release` | sekali, sebelum `api` dan `worker`, tiap versi baru |
| `api` | `apps/api` | bawaan citra | **1** (batas percobaan login disimpan di memori proses) |
| `worker` | `apps/api` | `python -m app.agent.worker` | 1, hidup terus |
| `web` | `apps/web` | bawaan citra | 1, dibuka lewat HTTPS |

Hanya `web` yang perlu terbuka ke internet. Peramban memanggil `/api/*` pada alamat `web`, lalu `web` meneruskannya ke `api`.

## Variabel tiap bagian

Buat semua sandi secara acak dan simpan di pengelola rahasia milik penyedia, bukan di repo.

| Bagian | Variabel |
| --- | --- |
| `release` | `MIGRATION_DATABASE_URL` (pemilik database), `API_DB_PASSWORD`, `WORKER_DB_PASSWORD` (masing-masing minimal 16 karakter) |
| `api` | `APP_ENV=demo`, `DATABASE_URL` (memakai `repasok_api`), `SESSION_SECRET` (acak, minimal 32 karakter), `ALLOWED_ORIGINS` (alamat HTTPS `web`), `PORT` dan `HOST` bila diminta penyedia |
| `worker` | `APP_ENV=demo`, `WORKER_DATABASE_URL` (memakai `repasok_worker`), `GEMINI_API_KEY`, `GEMINI_MODEL` |
| `web` | `API_INTERNAL_URL` (alamat `api` dari sisi `web`), `PORT` bila diminta penyedia |

Bentuk URL database: `postgresql+psycopg://NAMA:SANDI@HOST:5432/NAMA_DATABASE`.

- **`MIGRATION_DATABASE_URL` hanya untuk `release`** dan perintah data demo. Jangan berikan ke `api` atau `worker`.
- **`API_INTERNAL_URL` dibaca saat citra `web` dibangun**, bukan saat dijalankan. Ganti alamat berarti bangun ulang.
- Bila jaringan privat penyedia memakai IPv6, beri `api` variabel `HOST=::`.
- `DEFAULT_TIMEZONE` dan `POLICY_VERSION` harus sama di `api` dan `worker`.

## Data demo

Jalankan sebagai tugas sekali jalan dari citra `apps/api`, dengan `APP_ENV=demo`, `ALLOW_DEMO_SEED=true`, `DEMO_PASSWORD`, dan `MIGRATION_DATABASE_URL`:

```bash
python -m app.seed_demo          # pertama kali
python -m app.reset_demo --yes   # mengembalikan ke awal
python -m app.reset_demo --yes --jika-kedaluwarsa   # hanya bila batas perubahannya sudah lewat
```

Batas perubahan jadwal demo adalah pukul 23.59 pada hari data dibuat. **Jalankan reset tiap pagi dan sebelum penilaian**, kalau tidak usulan baru tidak bisa dibuat. Reset menghapus pesanan, stok, analisis, usulan, dan riwayat, termasuk pekerjaan penguji yang sedang berlangsung. Akun dan sesi tetap. Reset ditolak bila database berisi data di luar distributor demo.

## Memeriksa setelah dipasang

`GET https://<alamat-web>/api/v1/ready`

```json
{"status":"ok","database":"ok","migrations":"ok","db_role":"limited","worker":"ok","model_mode":"LIVE"}
```

| `status` | HTTP | Arti |
| --- | --- | --- |
| `ok` | 200 | Semua siap |
| `degraded` | 200 | API siap, tetapi pekerja belum pernah melapor atau tidak melapor lebih dari 2 menit. Dengan `AGENT_ON_DEMAND=true`: koneksi agen gagal (`worker: unavailable`) atau kunci model belum ada |
| `not_ready` | 503 | Database tidak terhubung, migrasi tertinggal, atau koneksi layanan berhak penuh (`db_role` `superuser` atau `owner`) |

`model_mode` harus `LIVE` untuk penilaian; `MOCK` berarti model tiruan. `GET /health` hanya menyatakan proses `api` hidup.

## Belum dikerjakan

Memilih penyedia dan membuat akun, HTTPS dan domain, cadangan database, pemantauan, uji dari perangkat dan jaringan luar, serta evaluasi Gemini sungguhan.
