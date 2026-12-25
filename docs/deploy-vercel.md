# Memasang RePasok Gratis: Vercel + Supabase

**Belum ada yang di-deploy dan panduan ini belum dicoba di Vercel maupun Supabase.** Yang sudah diuji di komputer pengembang: alur tiga akun tanpa proses pekerja (`UJI_ON_DEMAND=1 bash scripts/uji-operasional.sh`), serta perintah pemasangan database pada tiruan Supabase (pemilik bukan superuser, hak Data API bawaan, pooler mode transaksi PgBouncer). Untuk server yang bisa menjalankan proses terus-menerus, pakai [panduan umum](deploy.md).

## Bedanya dengan server biasa

| Hal | Server biasa | Vercel + Supabase |
| --- | --- | --- |
| Agen | Proses `worker` hidup terus | Tidak ada `worker`; `api` menjalankan agen saat diminta (`AGENT_ON_DEMAND=true`) |
| Pemicu | Antrean diperiksa terus | Web memanggil `POST /api/v1/agent/run` setelah tiap perubahan data dan selama analisis menunggu |
| Kunci Gemini | Hanya di `worker` | Ada di proyek `api` |
| Database | `db` sendiri | Supabase, lewat pooler |

Akibat yang perlu diketahui:

- Analisis berjalan di dalam satu permintaan `api` (batas 300 detik; agen sendiri berhenti di 60 detik per analisis). Bila permintaan itu terputus, analisis diambil lagi setelah 90 detik saat seseorang membuka halaman analisisnya.
- Kunci model berada di lingkungan yang sama dengan `api`. Agen tetap memakai koneksi database `repasok_worker` yang tidak bisa mengubah jadwal.
- Batas percobaan login disimpan di memori tiap proses, jadi lebih longgar bila Vercel menjalankan beberapa proses sekaligus.

## Langkah

### 1. Gabungkan ke `main`

Alur GitHub untuk database hanya muncul dan berjalan dari cabang utama. Tinjau dan gabungkan cabang ini dulu.

### 2. Buat proyek Supabase

1. Buat proyek di wilayah **Singapura** (dekat dengan wilayah `api`, `sin1`). Simpan sandi database.
2. Matikan Data API: halaman *Data API* (`https://supabase.com/dashboard/project/_/integrations/data_api/overview`), matikan **Enable Data API**. Aplikasi tidak memakainya.
3. Jangan aktifkan RLS otomatis untuk tabel aplikasi. Langkah pemasangan berhenti dengan pesan jelas bila ada tabel ber-RLS tanpa kebijakan.
4. Tombol **Connect** di atas halaman proyek menampilkan alamat pooler. Catat alamat *Session pooler* (port 5432) dan *Transaction pooler* (port 6543). Sambungan langsung (*Direct*) hanya IPv6, jadi tidak dipakai.

### 3. Siapkan sandi acak

Jalankan empat kali, sekali untuk tiap sandi (`API_DB_PASSWORD`, `WORKER_DB_PASSWORD`, `DEMO_PASSWORD`, `SESSION_SECRET`). Hasilnya hanya huruf dan angka, jadi aman ditaruh di dalam URL.

```powershell
python -c "import secrets; print(secrets.token_hex(24))"
```

Bila sandi database Supabase memuat tanda seperti `@`, `#`, atau `/`, tanda itu harus ditulis dalam bentuk URL (`%40`, `%23`, `%2F`).

### 4. Pasang database lewat GitHub

Di repo GitHub: **Settings → Secrets and variables → Actions → New repository secret**.

| Secret | Isi |
| --- | --- |
| `MIGRATION_DATABASE_URL` | `postgresql+psycopg://postgres.REF:SANDI_DATABASE@HOST_POOLER:5432/postgres` |
| `API_DB_PASSWORD` | sandi acak |
| `WORKER_DB_PASSWORD` | sandi acak |
| `DEMO_PASSWORD` | sandi akun demo (minimal 8 karakter) |

`REF` adalah kode proyek Supabase. Lalu tab **Actions → Database demo → Run workflow**, pilih tugas **siapkan**. Langkah ini memasang tabel, mencabut hak Data API, memberi login pada `repasok_api` dan `repasok_worker`, dan mengisi data demo.

### 5. Proyek Vercel untuk `api`

Impor repo, atur **Root Directory** ke `apps/api`, lalu isi variabel lingkungan:

| Variabel | Isi |
| --- | --- |
| `APP_ENV` | `demo` |
| `AGENT_ON_DEMAND` | `true` |
| `DATABASE_URL` | `postgresql+psycopg://repasok_api.REF:API_DB_PASSWORD@HOST_POOLER:6543/postgres` |
| `WORKER_DATABASE_URL` | `postgresql+psycopg://repasok_worker.REF:WORKER_DB_PASSWORD@HOST_POOLER:6543/postgres` |
| `SESSION_SECRET` | sandi acak |
| `ALLOWED_ORIGINS` | alamat HTTPS proyek `web` (diisi setelah langkah 6) |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | kunci dan nama model |

Jangan isi `MIGRATION_DATABASE_URL` di Vercel. Pengaturan wilayah dan batas waktu sudah ada di [apps/api/vercel.json](../apps/api/vercel.json).

### 6. Proyek Vercel untuk `web`

Impor repo yang sama sekali lagi, atur **Root Directory** ke `apps/web`, dan isi `API_INTERNAL_URL` dengan alamat proyek `api` (`https://....vercel.app`) **sebelum** dibangun; ganti alamat berarti bangun ulang. Setelah jadi, isi `ALLOWED_ORIGINS` di proyek `api` dengan alamat `web`, lalu bangun ulang `api`.

### 7. Periksa

`GET https://<alamat-web>/api/v1/ready` harus menjawab:

```json
{"status":"ok","database":"ok","migrations":"ok","db_role":"limited","worker":"on_demand","model_mode":"LIVE"}
```

Lalu jalankan satu analisis dengan akun demo. Akun: `distributor`, `toko_a`, `toko_b`, `toko_c`.

## Reset data demo

Alur **Database demo** memeriksa data tiap jam dan menggantinya hanya bila batas perubahannya (23.59 WITA) sudah lewat. Jadwal GitHub bisa terlambat, jadi sebelum penilaian jalankan manual (**Run workflow**, tugas **reset**). Reset menghapus pesanan, stok, analisis, usulan, dan riwayat.

GitHub mematikan jadwal di repo publik yang tidak berubah selama 60 hari. Supabase gratis menjeda proyek yang lama tidak dipakai; bila terjadi, aktifkan lagi dari dashboard.
