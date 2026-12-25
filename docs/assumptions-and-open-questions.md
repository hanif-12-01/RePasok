# Asumsi dan Pertanyaan Terbuka yang Wajib Divalidasi

Sumber: **TukarGiliran / Draf Teknis 0.1** (hlm. 1, 3, 4, 7, 8, 10, 11, 13) serta temuan saat implementasi. Diperbarui **25 Desember 2026**. **Jangan anggap bagian A dan B final sebelum dikonfirmasi tim/distributor.**

## A. Validasi Bisnis & Operasional (Prioritas Utama)

1. **Apakah pesanan yang sudah dibayar masih boleh bertukar jadwal sebelum label dibuat?** (hlm. 1 & 13)
   - Kode saat ini **menolak** `PAID` (`PAID_ORDER_NEEDS_POLICY`).
   - Dapatkan minimal satu contoh nyata beserta batas waktu (`cutoff_at`) perubahan tanpa mengubah biaya.
2. **Alasan toko bersedia menunda pengiriman** (hlm. 13)
   - Konfirmasi kendala rak/waktu penerimaan, batas tunda, dan kondisi penolakan.
3. **Metrik manfaat terukur** (hlm. 13)
   - Pisahkan pencatatan hasil aktual dari proyeksi simulasi.
4. **Konversi satuan & SKU** (hlm. 6 & 7)
   - Belum ada konversi: stok dengan satuan berbeda dari pesanan tidak dipakai (`STOCK_UNIT_MISMATCH`).
5. **Satu angka kebutuhan harian untuk 7 hari & batas usia data 24 jam** (hlm. 6 & 13)
   - Toko C dan batas 24 jam adalah usulan tambahan yang perlu disepakati.
6. **Zona waktu tujuan** (hlm. 7)
   - Satu nilai `DEFAULT_TIMEZONE=Asia/Makassar` untuk semua. Konfirmasi apakah perlu per rute/toko.
7. **Aturan kandidat yang ditambahkan saat implementasi** — perlu disetujui tim:
   - maksimal 2 kandidat diuji, dipilih menurut batas perubahan paling awal;
   - toko dengan lebih dari satu kiriman aktif untuk SKU yang sama dikecualikan;
   - pasangan yang pernah ditolak tidak ditawarkan lagi selama jadwalnya belum berubah.
8. **Perubahan status label** — server menerima perpindahan antar status apa pun (mis. `LOADED` → `ALLOCATED`). Tentukan apakah harus satu arah.
9. **Validasi slot dan pesanan** — server menolak tanggal tiba yang sudah lewat, batas perubahan setelah tanggal tiba, dan tanggal tiba di luar rentang penerimaan toko. Aturan ini ditambahkan saat implementasi; perlu disetujui tim.

## B. Celah Teknis yang Masih Terbuka

1. **UI web** sudah ada untuk semua layar, tetapi belum ditinjau tim dan belum diuji di ponsel fisik, Safari, atau Firefox.
2. **Pembersihan `holds` kedaluwarsa** berbeda dari Draf hlm. 9 ("pekerja berkala"): status `EXPIRED` ditandai saat usulan diakses, dan pekerja agen mengabaikan penahanan yang lewat waktu. Tim memutuskan apakah proses berkala masih perlu.
3. **Role database `api`** (hlm. 11)
   - Role terbatas `repasok_api` sudah ada dan dipakai oleh citra server serta tes. Stack Compose lokal masih memakai `repasok_admin`.
4. **Status awal usulan** — hak tabel tidak bisa mencegah pekerja menyisipkan `proposals.state` selain `DRAFT`. Pertimbangkan trigger/constraint.
5. **Pemisahan data per sesi penguji** (hlm. 11)
   - Belum ada; semua penguji berbagi data demo yang sama.
6. **Rate limiting** — ada untuk login (per nama pengguna, di memori proses) dan analisis baru (per distributor). Belum ada batas per IP atau untuk endpoint lain. Karena dihitung per nama pengguna, orang lain bisa menahan login sebuah akun demo sampai 60 detik; angkanya perlu disetujui tim.
7. **Biaya hash sandi** — login butuh sekitar 1,5 detik pada mesin yang sedang sibuk; ukur di server demo.
8. **Retensi** `audit_events`, `requests`, dan `sessions` belum ditentukan.
9. **Data demo cepat kedaluwarsa** — batas perubahan habis di akhir hari seed dan stok basi setelah 24 jam. Alur GitHub **Database demo** memeriksanya tiap jam dan mengganti data yang sudah kedaluwarsa (`app.reset_demo --yes --jika-kedaluwarsa`). Jadwal GitHub bisa terlambat atau terlewat, jadi reset manual sebelum penilaian tetap perlu. Akses juri belum ditetapkan.
10. **Ketersediaan model** (hlm. 3 & 4)
    - `gemini-3.5-flash-lite` baru berhasil sekali di situs publik (25 Des 2026). Lima instruksi berbeda sesuai harapan, masing-masing sekali, dari komputer pengembang (25 Des 2026). Keandalan berulang belum diuji.
11. **Kesesuaian runtime** — verifikasi memakai Python 3.12, PostgreSQL 17, dan citra Node.js 22 untuk `web`. Belum dicoba di layanan hosting.
12. **Kebutuhan tampilan tanpa login & tenggat lomba** (hlm. 12 & 13)
    - Demo 90–180 detik (min. 720p, satu pengambilan); aplikasi dan pratinjau poster dapat diakses tanpa login hingga minimal 19 Januari 2027 23.59 WIB; unggah paling lambat 6 Januari 2027 23.59 WIB (target internal 18.00 WIB). Selaraskan "tanpa login" dengan aturan sesi dan pemisahan data toko.
13. **Kasus uji acuan** (hlm. 10) — fixture stok hanya menguji proyeksi dan kelas hasil. Tidak ada tes integrasi yang di-`skip` lagi bila database uji tersedia.

## C. Sudah Diputuskan di Kode (Tim Perlu Meninjau)

| Pertanyaan lama | Keputusan |
| --- | --- |
| Mekanisme autentikasi & CSRF | Akun nama+sandi (`scrypt`), sesi database di cookie `HttpOnly` 8 jam, header `X-CSRF-Token` |
| Alur jawaban `WAITING_INPUT` | Lewat `POST /api/v1/stocks`; tugas lama ditutup, tugas baru diantrekan |
| Izin SQL pekerja | Role `repasok_worker` dengan hak tabel/kolom (migrasi `0002`), tanpa tulis pada `orders`/`slots` |
| Nama tabel peristiwa agen | `agent_events` (kolom `stage`) |
| Penguncian dependensi | `apps/api/uv.lock` dan `apps/web/package-lock.json` |
