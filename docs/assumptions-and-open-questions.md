# Asumsi dan Pertanyaan Terbuka yang Wajib Divalidasi

Seluruh poin di bawah diambil dari **TukarGiliran / Draf Teknis 0.1** (hlm. 1, 3, 4, 7, 8, 10, 11, 13) serta temuan saat menyusun kerangka awal repositori. **Jangan anggap poin-poin ini sudah final sebelum dikonfirmasi tim/distributor.**

## A. Validasi Bisnis & Operasional (Prioritas Utama)

1. **Apakah pesanan yang sudah dibayar masih boleh bertukar jadwal sebelum label dibuat?** (hlm. 1 & 13)
   - Dapatkan minimal satu contoh nyata beserta batas waktu (`cutoff_at`) perubahan tanpa mengubah biaya.
   - Jika urutan terkunci setelah bayar, batasi cakupan versi pertama ke tahap alokasi sebelum pemesanan angkutan.
2. **Alasan toko bersedia menunda pengiriman** (hlm. 13)
   - Konfirmasi kendala rak/waktu penerimaan, batas tunda yang dapat diterima, dan kondisi penolakan.
3. **Metrik manfaat terukur** (hlm. 13)
   - Pastikan pencatatan hasil aktual dipisahkan dari proyeksi simulasi (untuk membandingkan kekurangan unit, kelebihan kapasitas, waktu keputusan, dan tingkat persetujuan).
4. **Konversi satuan & SKU** (hlm. 6 & 7)
   - Sepakati satuan standar (`unit`) dan tabel/aturan konversi satuan sebelum mengaktifkan validasi otomatis.
5. **Satu angka kebutuhan harian untuk 7 hari & batas usia data 24 jam** (hlm. 6 & 13)
   - Draf mencatat bahwa skenario awal berasal dari kajian awal, sedangkan **Toko C** dan **batas usia data 24 jam** merupakan usulan tambahan yang perlu disepakati tim.
6. **Zona waktu tujuan (`Asia/Makassar`)** (hlm. 7)
   - Saat ini diset default `Asia/Makassar` (Kupang). Konfirmasi apakah rute lain membutuhkan zona waktu per `route_id`/`store_id` atau per distributor.
7. **Status `order_ref` / kode samaran yang dikirim ke model** (hlm. 11)
   - Sepakati skema pemetaan alias (`PO-A` / `pair_AB`) agar model tidak menerima nama toko asli, alamat, kontak, atau stok rinci pihak lain.

## B. Celah Teknis & Kontrak Sistem yang Perlu Ditetapkan

1. **Mekanisme autentikasi & CSRF** (hlm. 8 & 11)
   - Draf menetapkan cookie `HttpOnly` + `Secure` dan perlindungan CSRF, tetapi jalur login/logout/refresh/cek sesi belum tercantum di tabel API hlm. 8. Tim perlu menetapkan apakah memakai login kredensial demo, sesi terisolasi per penguji, dan nama header/token CSRF.
2. **Alur klarifikasi `WAITING_INPUT`** (hlm. 4, 5, 8)
   - Tentukan endpoint untuk menjawab pertanyaan `request_input` (lewat `POST /api/v1/stocks` saja atau endpoint terpisah) dan bagaimana keterkaitan ke `agent_job` lama/baru disimpan.
3. **Pemisahan data per sesi penguji** (hlm. 11)
   - Draf menyebut "Pisahkan data per sesi penguji" pada lingkungan demo. Tentukan apakah memakai kolom `tenant_id`/`session_group_id`, database terpisah, atau akun demo terpisah.
4. **Izin SQL untuk `repasok_worker`** (hlm. 4 & 11)
   - Draf menegaskan pekerja tidak punya izin mengubah jadwal, tetapi juga menyebut pekerja/proses berkala melepas `holds` kedaluwarsa dan menandai usulan lama `STALE`. Tetapkan apakah transisi `holds`/`proposals.state` dilakukan via izin kolom terbatas, stored function `SECURITY DEFINER`, atau endpoint/scheduler terpisah.
5. **Konfigurasi role DB `api` vs `migrator`** (hlm. 11)
   - `compose.yaml` lokal sementara menggunakan `repasok_admin` untuk `api` sebagai placeholder; pisahkan sebelum rilis publik/uji keamanan.
6. **Penamaan & skema tabel `agent_events`** (hlm. 7)
   - Draf menyebut "`agent_jobs` dan `events`"; kerangka menggunakan `agent_events` agar eksplisit. Konfirmasi nama tabel final dan strategi retensi `audit_events`/`requests`.
7. **Cakupan `TukarGiliran-Uji-Stok.json`** (hlm. 10) — berkas sudah ada di `apps/api/tests/fixtures/`
   - Berkas ini hanya menguji proyeksi stok dan kelas hasil. Tim masih perlu menyiapkan kasus acuan untuk penyaringan kelayakan, peringkat, dan versi data.
8. **Ketersediaan model & penguncian versi dependensi** (hlm. 3 & 4)
   - Uji akses `GEMINI_MODEL=gemini-3.6-flash` saat kredensial sah tersedia.
   - Draf menargetkan **Python 3.12**, **Node.js 22**, **Next.js 16**, **PostgreSQL 17**, **FastAPI**, **Pydantic 2**, dan **Google Gen AI SDK**. Mesin lokal saat setup awal terdeteksi memakai Python `3.13.5` dan Node.js `v24.18.0`; pastikan kompatibilitas dan kunci versi terpasang (`lockfile`) setelah pengujian instalasi.
9. **Kebutuhan tampilan tanpa login & tenggat lomba** (hlm. 12 & 13)
   - Guidebook (dikutip di Draf hlm. 13) meminta demo nyata 90–180 detik (min. 720p, satu pengambilan), aplikasi dan pratinjau poster dapat diakses tanpa login hingga minimal 19 Januari 2027 23.59 WIB, serta tenggat unggah 6 Januari 2027 23.59 WIB (target internal 18.00 WIB). Pastikan mekanisme "tanpa login" untuk juri/pratinjau tetap selaras dengan aturan keamanan cookie & pemisahan data toko.
