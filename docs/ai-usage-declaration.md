# Draf Deklarasi Penggunaan AI — RePasok

*Sebelumnya bernama **TukarGiliran**.* Sesuai catatan pada laporan sumber **TukarGiliran / Draf Teknis 0.1** (hlm. 1 dan 13) yang mengacu pada Guidebook GDGoC IPB Software Development Tech League 2026:

> Dokumen ini merupakan **draf placeholder** yang harus diperbarui dan ditandatangani oleh anggota tim sebelum pengumpulan final (target internal 6 Januari 2027 pukul 18.00 WIB; tenggat resmi 23.59 WIB).

## Catatan Awal

- **Tahap:** Penyusunan kerangka awal (setup awal) repositori berdasarkan laporan Draf Teknis 0.1.
- **Bantuan AI:** Digunakan untuk menyiapkan kerangka struktur folder, stub API/domain/agen/web, template Docker Compose, dan merangkum daftar asumsi yang masih perlu divalidasi tim.
- **24 Desember 2026, Claude (Claude Code):** menambahkan uji 192 skenario beserta fixture-nya, memperbarui catatan dokumen terkait, dan meng-commit kode domain yang sebelumnya belum tersimpan (tim perlu mencatat siapa/alat apa yang menulis kode domain tersebut).
- **Hal yang Wajib Ditinjau & Dimiliki Tim:** Logika inti simulasi deterministik, skema final & izin basis data, autentikasi/CSRF, antarmuka pengguna utama, pengujian dengan data resmi, integrasi langsung ke Gemini API, serta seluruh keputusan arsitektur dan klaim pada proposal lomba.
- **Data:** Seluruh contoh angka pada laporan Draf Teknis 0.1 bersifat sintetis; belum ada data mitra/distributor nyata yang dimasukkan ke repositori.

## Catatan 24 Desember 2026 — Implementasi oleh Agen Claude Code

Beberapa agen Claude Code bekerja paralel atas arahan pengguna, dengan satu agen koordinator. Yang ditulis agen AI:

| Bagian | Isi | Tes otomatis |
| --- | --- | --- |
| API, autentikasi, skema | Endpoint sesi/stok/slot/toko/pesanan/analisis, model dan migrasi, hak role pekerja, seed demo, konfigurasi Docker | Tes unit dan integrasi |
| Agen aplikasi | Pekerja, eksekutor alat, adaptor Gemini, penyimpanan SQL | Tes unit (model tiruan) dan integrasi |
| Web | Klien API, tipe, dan konfigurasi (`apps/web/src/lib`). Layar masuk, Kondisi toko, Antrean, dan Analisis juga sempat dibuat, lalu dikeluarkan atas keputusan tim dan hanya disimpan di branch lokal `cadangan/ui-web` | Lihat catatan 25 Desember di bawah |
| Dokumentasi | Pembaruan README dan `docs/` | — |

- **Hasil verifikasi:** `pytest` pada PostgreSQL 17: 163 lulus, 7 dilewati. Agen QA (Claude Code) kemudian meninjau kode, memperbaiki beberapa bug, dan menjalankan alur demo di peramban terhadap API lokal dengan model tiruan, saat layar tersebut masih ada.
- **Alur persetujuan (menyusul pada hari yang sama):** Claude (Claude Code) menulis publikasi usulan, keputusan toko, pengesahan atomik, riwayat, kontrak dan tipe web terkait, tes integrasinya, serta memperbarui README, atas permintaan anggota tim. Belum ada tinjauan manusia.
- **Landing page (menyusul pada hari yang sama):** Claude (Claude Code) dan sub-agennya menulis halaman `/`, komponennya, dan skrip Blender untuk gambar maket, berdasarkan creative brief dari anggota tim. Gambar dirender dari skrip itu, tanpa aset pihak ketiga dan tanpa layanan video generatif. Belum ada tinjauan manusia.
- **Hero baru dan storyboard (menyusul pada hari yang sama):** atas permintaan anggota tim, Claude (Claude Code) menulis adegan Blender baru (`apps/web/assets-src/blender/`), memasang hero-nya di halaman `/`, dan menyusun storyboard frame diam (`apps/web/assets-src/storyboard/`, `docs/landing-storyboard.md`). Anggota tim menyetujui arah desain hero; kodenya belum ditinjau manusia. Higgsfield belum dipakai.
- **Uji 3D V3 (menyusul pada hari yang sama):** atas persetujuan anggota tim, Claude (Claude Code) memasang `three` 0.188.0, menulis `apps/web/assets-src/blender/network.py`, model `public/landing/v3/network.glb`, komponen `NetworkScene` dan `HeroExperience`, serta rute uji `/lab/3d`. Model dibuat dari skrip tanpa aset pihak ketiga; decoder Draco berasal dari paket three (Apache 2.0). Kodenya belum ditinjau manusia.
- **Hero V3 di halaman `/` (menyusul pada hari yang sama):** atas permintaan anggota tim, Claude (Claude Code) memasang hero 3D di `/` (mode jadwal, titik pilih, jeda, zoom, reset, tampilan ringan), mengganti header, menghapus hero lama dan rute `/lab/3d`, serta menulis `apps/web/e2e/hero.spec.ts` (14 tes, lulus di Edge). Kodenya belum ditinjau manusia.
- **Seluruh landing V3 (menyusul pada hari yang sama):** atas permintaan anggota tim, Claude (Claude Code) menulis bagian Tantangan, tur empat bab, Schedule Lab, Kendali AI, demo persetujuan, penutup, dan header; memperbarui model Blender; serta menulis tesnya (38 lulus di Edge) dan merekam alurnya. Hasil uji dan batasannya ada di `docs/landing-v3-rencana.md`. Kodenya belum ditinjau manusia.
- **Foto pengganti 3D (menyusul pada hari yang sama):** atas permintaan anggota tim, Claude (Claude Code) mengganti seluruh gambar 3D landing dengan foto dari Pexels (`docs/landing-foto.md`), menghapus komponen 3D dan paket `three`, menyusun ulang bagian Tantangan, merapatkan tur, serta memperbarui tesnya. Foto bukan hasil AI. Kodenya belum ditinjau manusia.
- **3D realistis (menyusul pada hari yang sama):** atas permintaan anggota tim, Claude (Claude Code) mengembalikan adegan 3D dan paket `three`, menyusun ulang modelnya dari aset pihak ketiga berlisensi CC BY 4.0 dan CC0 (`docs/landing-aset.md`) lewat `apps/web/assets-src/blender/realistic.py` dan `textures.py`, menyisakan tiga foto, serta memperbarui tesnya. Model pihak ketiga itu tidak dibuat oleh Claude. Kodenya belum ditinjau manusia.
- **Layar operasional (25 Desember 2026):** atas permintaan anggota tim, Claude (Claude Code) menulis halaman masuk, daftar usulan, dan enam layar operasional (`apps/web/src/screens/`); sebagian diadaptasi dari layar lama buatan Claude di `cadangan/ui-web`. Claude juga menulis `GET /proposals`, penunjuk tugas pengganti, validasi tanggal slot dan pesanan, pekerja model tiruan untuk uji, batas laju login dan analisis, tautan masuk di landing, serta tes API dan tes peramban tiga akun. Gemini tidak dipanggil. Kodenya belum ditinjau manusia.
- **Persiapan server (25 Desember 2026):** atas persetujuan anggota tim, Claude (Claude Code) menulis citra produksi web dan API, role database `repasok_api`, perintah rilis dan reset demo, `GET /ready` beserta tanda hidup pekerja, tesnya, dan `docs/deploy.md`. Tidak ada deploy dan Gemini tidak dipanggil. Kodenya belum ditinjau manusia.
- **Vercel dan Supabase (25 Desember 2026):** atas persetujuan anggota tim, Claude (Claude Code) menulis mode agen saat diminta (`AGENT_ON_DEMAND`, `POST /agent/run`), pemicunya di web, penyesuaian untuk pooler database, pencabutan hak Data API saat rilis, `apps/api/vercel.json`, alur GitHub untuk database demo, tesnya, dan `docs/deploy-vercel.md`. Tidak ada deploy dan Gemini tidak dipanggil. Kodenya belum ditinjau manusia.
- **Deploy dan uji Gemini (25 Desember 2026):** anggota tim memasang web dan API di Vercel serta database di Supabase dengan panduan Claude (Claude Code); sandi dan kunci diisi anggota tim sendiri. Atas izin anggota tim, Claude menjalankan satu analisis dengan Gemini sungguhan pada data demo sintetis (`gemini-3.6-flash`): `read_case` dan `find_candidates` berhasil, panggilan ketiga berakhir HTTP 504 karena anggaran 60 detik habis. Claude lalu menurunkan tingkat berpikir model ke `low`, melaporkan 504 sebagai batas waktu, dan menambah tesnya. Kodenya belum ditinjau manusia.
- **Pemilihan model dan uji akurasi (25 Desember 2026):** atas pilihan dan izin anggota tim, analisis diulang dengan `gemini-3.6-flash` (tingkat berpikir `low`) dan `gemini-3.8-flash`; keduanya kehabisan waktu. Dengan `gemini-3.5-flash-lite` analisis selesai sampai draf. Di situs demo, anggota tim mengetik sandi tiap akun dan Claude (Claude Code) menekan tombol kirim, setuju, dan sahkan, lalu menjalankan reset data demo. Claude menghitung ulang hasil itu secara terpisah, menulis `test_agent_accuracy.py`, mengganti model bawaan, dan memperbarui dokumen. Kodenya belum ditinjau manusia.
- **Instruksi distributor dan rencana agen (25 Desember 2026):** atas persetujuan anggota tim, Claude (Claude Code) menulis alat `plan_task`, penggantian nama toko menjadi kode, penegakan batasan di server, kolom instruksi dan panel "Rencana agen", toko demo D–F, batas 5 kandidat, beserta tesnya. Kodenya diuji dengan model tiruan; lalu, atas izin anggota tim, Claude menjalankan lima instruksi pada data demo sintetis dengan Gemini sungguhan (`gemini-3.5-flash-lite`) dan kelimanya sesuai harapan.
- **Pernyataan tim:** anggota tim menyampaikan kepada asisten bahwa pengerjaan oleh AI diperbolehkan pada lomba ini. Konfirmasi tertulis dari panitia belum dicatat di sini.
- **Kewajiban tim:** seluruh kode dan dokumen di atas **masih harus ditinjau**, dan anggota tim harus mampu menjelaskannya sebelum diklaim dalam pengumpulan lomba.

### Eksekusi Gemini langsung yang tidak disengaja

- **Kapan:** 24 Desember 2026, sekitar 06.33–06.34 UTC.
- **Sebab:** saat memverifikasi Docker, `GEMINI_API_KEY` yang ada di shell mengalahkan `--env-file` tanpa kunci, sehingga layanan `worker` memanggil Gemini sungguhan.
- **Yang terjadi:** pada database sekali pakai berisi data demo sintetis, model menghasilkan tiga panggilan alat yang berhasil (`read_case`, `find_candidates`, `simulate_pair`), lalu satu permintaan gagal dengan HTTP 504; tugas berakhir `INCOMPLETE` / `TIME_LIMIT`.
- **Dampak:** memakai kuota pemilik kunci. Tidak ada jadwal yang diubah, tidak ada data nyata yang dikirim, dan kunci tidak dicetak. Container dihentikan dan pemeriksaan berikutnya dijalankan dengan variabel dikosongkan.
- **Status:** ini **bukan** evaluasi atau demonstrasi integrasi Gemini dan tidak boleh disajikan sebagai bukti mutu.
