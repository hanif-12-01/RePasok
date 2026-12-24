# Rencana Landing V3

Tanggal audit: 24 Desember 2026. Acuan: `RePasok_Master_Prompt_Landing_V3.md`.
Status: rencana disetujui; B1 dan B2 selesai dibuat dan diuji (bagian 9 dan 10). B3 dan seterusnya belum dikerjakan.

Wireframe: [desktop](../apps/web/assets-src/v3-wireframe/wireframe-desktop.png) · [ponsel](../apps/web/assets-src/v3-wireframe/wireframe-mobile.png).
Gambar 3D di wireframe masih render diam (EEVEE); kontrolnya belum berfungsi.

## 1. Hasil audit

| Hal | Keadaan |
| --- | --- |
| Branch | `feat/landing-page` dari `0221c5f`; seluruh landing, aset, dan dokumen **belum di-commit** |
| Remote | `main` `e8fe604` (README baru) lebih maju satu commit; perubahan README lokal perlu direkonsiliasi |
| Stack | Next 16.5.3, React 19.3.1, TypeScript 5.9.3, Playwright 1.66.1 (baru satu smoke test yang dilewati) |
| Rute | `/` landing. `/kondisi-toko`, `/antrean`, `/analisis/[id]`, `/usulan/[id]`, `/pengesahan/[id]`, `/riwayat` masih kerangka |
| Repositori | Publik, jadi tautan `Lihat repositori` boleh dipakai |
| Fixture | Cocok dengan tabel brief (`ab` PASS 4/4, `ac` PASS 4/4, `abAfterChange` FRAGILE 2/4) |
| Higgsfield | Akun yang dicek tidak punya kredit; klip sinematik ditunda (P1) |

CTA `Masuk` dan `Buka aplikasi` dihilangkan selama rute aplikasi masih kerangka.

## 2. Yang dipakai ulang

| Aset atau kode | Pemakaian di V3 |
| --- | --- |
| `assets-src/blender/hero.py`, `render.py` | Sumber geometri untuk GLB dan poster |
| Enam frame storyboard | Tur cara kerja versi ringan dan fallback |
| `Demo.tsx` | Alur setuju, stale, dan replanning; dipindah ke reducer murni dengan penjaga transisi |
| `StockChart.tsx` | Ditambah hari terkendali agar sinkron dengan scrubber |
| `WeekStrip.tsx`, `MobileMenu.tsx`, `landing.ts`, fixture | Dipakai apa adanya atau dengan perubahan kecil |

`HeroStage.tsx` dan hero terang yang sudah terpasang diganti.

## 3. Peta halaman dan komponen

| Bagian | Latar | Komponen | State |
| --- | --- | --- | --- |
| Hero Model Explorer | forest | `HeroExperience`, `NetworkScene`, `SceneHotspots` | mode, titik terpilih, kamera, jeda |
| Tantangan | ivory | `ProblemNarrative` | fokus A/B, hari |
| Cara kerja (tur 4 bab) | gelap | `GuidedSupplyTour` | bab |
| Schedule Lab | ivory | `ScheduleLab`, `StockChart`, `StockVisual` | mode, hari, putar |
| Kendali AI dan persetujuan (`#coba`) | terang | `DecisionDemo` (reducer murni) | fase usulan |
| Penutup | gelap | footer | — |

`page.tsx` tetap Server Component. Hanya satu canvas WebGL yang aktif.

## 4. Dependensi baru

| Paket | Versi | Lisensi | Alasan |
| --- | --- | --- | --- |
| `three` | 0.188.0 (19 MB terurai, di-lazy-load) | MIT | Merender GLB, orbit terbatas, hotspot |
| `@types/three` (dev) | 0.188.0 | MIT | Tipe |

Tidak memakai React Three Fiber atau drei. Fiber 9.8.2 mensyaratkan React `<19.4`, sedangkan proyek memakai `^19`; satu adegan cukup ditulis langsung dengan Three.js, sama seperti ThermoBreath.

## 5. Uji kelayakan 3D yang sudah dilakukan

Adegan hero saat ini diekspor dari Blender dan digabung per kelompok dan material:
904 objek menjadi 133 mesh, 62.640 segitiga, GLB 3,9 MB atau **0,59 MB dengan Draco**.

Belum diuji: tampilan dan kelancaran di peramban. Cahaya real-time akan lebih datar daripada render Cycles.

## 6. Urutan kerja

| Tahap | Isi | Selesai bila |
| --- | --- | --- |
| B1 | Uji 3D di peramban: ekspor panggung gelap, putar, pilih toko | Tim melihatnya berjalan dan menyetujui tampilannya |
| B2 | Hero penuh: poster, hotspot, mode, jeda, reset, fallback | V01, V02, V03, V12 |
| B3 | Tantangan dan Schedule Lab | V05, V06 |
| C | Tur empat bab | V04 |
| D | Kendali AI dan persetujuan | V07–V11 |
| E | Aksesibilitas, performa, dokumentasi, tes Playwright | V13, V15, V16 |

B1 didahulukan karena itulah risiko terbesar. Kode V3 ditulis di rute `/` yang sama.

## 7. Risiko

| Risiko | Penanganan |
| --- | --- |
| Tampilan 3D real-time jauh di bawah render | B1; bila tidak layak, poster render dengan interaksi lapisan HTML, dan V3 tidak disebut final |
| Ponsel lemah | Poster dahulu, tombol `Aktifkan 3D` |
| Pekerjaan lama hilang atau tercampur | Satu commit lokal cadangan sebelum B1, tanpa `.claude/`, tanpa push |
| Cakupan terlalu besar | P0 saja; suara dan video menyusul |
| Penggunaan AI dan guidebook | `docs/ai-usage-declaration.md` diperbarui tiap tahap; tim wajib meninjau dan mampu menjelaskan kodenya |

## 8. Bedanya dari brief

- H1 di 1440 px sebesar 74 px agar pas tiga baris.
- Gudang, A, B, C disusun ulang dalam satu alas; susunan hero lama tidak dipakai.
- Ponsel memakai poster lebih dulu, bukan langsung 3D.
- Flowlity tidak bisa dibuka dari sini (domain tidak ter-resolve); prinsipnya diambil dari uraian brief.

## 9. Hasil B1 (uji 3D, 24 Desember 2026)

Rute uji `/lab/3d` sudah dihapus setelah hero dipasang di `/` pada B2.

| Diuji di Edge, laptop Intel Iris Xe | Hasil |
| --- | --- |
| Pilih toko lewat label, keyboard, dan klik model | berfungsi |
| Putar (tombol dan geser) | berhenti di ±25°, sekitar 60 fps |
| Ponsel 390 dan 320 px (emulasi) | tanpa geser mendatar; geser tegak tetap menggulir |
| WebGL mati atau GLB gagal | poster dan label tetap berfungsi |
| Poster lawan 3D | selisih rata-rata warna di bawah 1% |
| Unduhan `/lab/3d` (build produksi) | ±1,0 MB: model 462 KB, chunk 3D 159 KB, decoder 87 KB, poster 97 KB |
| Konsol | tanpa error selain `favicon.ico` yang belum ada |

Belum diuji: ponsel fisik, Safari dan Firefox, jaringan lambat, pembaca layar.

Penyimpangan dari rencana: kamera perspektif lensa panjang (bukan ortografis) supaya sama persis dengan poster.

## 10. Hasil B2 (hero penuh di `/`, 24 Desember 2026)

Tes: `apps/web/e2e/hero.spec.ts`, 14 lulus di Edge terhadap server dev. Satu tes lama (`smoke.spec.ts`) masih di-`skip`.

```powershell
cd apps/web; $env:PLAYWRIGHT_CHANNEL = "msedge"; npm run test:e2e
```

| Uji | Hasil |
| --- | --- |
| V01 | 1440x900, 1366x768, 390x844, dan 320 px: judul dan CTA terbaca, tanpa geser mendatar |
| V02 | Seret, titik Gudang/A/B/C, putar ±25°, zoom 0,9–1,25, jeda, dan reset mengubah kamera dan info |
| V03 | A H6 → H2, B H2 → H6, C tetap; label `Belum disetujui`; posisi kendaraan tidak berubah |
| V12 | GLB gagal, WebGL mati, dan tanpa JavaScript: poster, angka, dan tautan tetap ada; demo berjalan di dua kasus pertama |

| Ukuran di build produksi, lokal tanpa pembatasan jaringan | Desktop 1440 | Ponsel 390 |
| --- | --- | --- |
| Unduhan awal `/` | ±1,2 MB (termasuk 3D) | ±440 KB (3D belum dimuat) |
| Pergeseran tata letak (CLS) | 0,003 | 0,000 |

Render berhenti saat hero di luar layar. Seret: median 16,6 ms per frame di laptop Intel Iris Xe.

Belum diuji: ponsel fisik, Safari dan Firefox, jaringan lambat, pembaca layar, serta pemilihan otomatis
`Tampilan ringan` untuk hemat data dan memori kecil (yang diuji hanya ponsel).

Perilaku yang perlu diketahui tim:

- Ponsel, mode hemat data, dan perangkat bermemori kecil mulai dari `Tampilan ringan`; 3D dinyalakan lewat tombol.
- `Reset tampilan` juga mengembalikan mode ke `Kondisi awal` dan pilihan ke Toko A.
- Menu `Kendali AI` sementara menuju bagian `#teknologi` sampai tahap D.
- Header belum menandai bagian yang sedang dibuka (diminta brief 5.1); dikerjakan bersama bagian lain halaman.
- `Masuk segera` dihapus dari header, tetapi masih ada di footer sampai bagian penutup dikerjakan.
