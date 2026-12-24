# Storyboard landing page

Status 24 Desember 2026: **digantikan oleh halaman interaktif.** Keadaan terbaru, tes, dan batasannya ada di [landing-v3-rencana.md bagian 11](landing-v3-rencana.md). Frame di bawah disimpan sebagai catatan perancangan dan tidak dipakai halaman.
Lembar bergambar: [`apps/web/assets-src/storyboard/storyboard.png`](../apps/web/assets-src/storyboard/storyboard.png).

Acuan: creative brief bagian 5. Rentang waktu hanya menunjukkan urutan; pengunjung bebas menggulir, melewati, dan kembali.

| ID | Acuan | Kamera | Teks HTML | Gerak | Tanpa gerak (reduced motion) |
| --- | --- | --- | --- | --- | --- |
| HERO | 0–6 dtk | Seluruh jaringan, dolly masuk pelan sekitar 4% | Tagline, dua tombol, nama toko dan gudang | Rute gudang ke toko menyala tipis | Gambar hero (sudah terpasang) |
| P1 | 6–9 dtk | Mendekati Toko A | 12 unit, 4 per hari, tiba H6 | Kartu kalender muncul, lencana amber | Frame P1 dengan kartu |
| P2 | 9–12 dtk | Pan ke Toko B | 30 unit, 2 per hari, tiba H2, rak lebih 6 | Kartu B muncul | Frame P2 dengan kartu |
| S1 | 12–16 dtk | Zoom keluar dan naik | Simulasi H1–H7, mencari pasangan jadwal | Garis data dari gudang ke kedua jadwal | Garis sudah tergambar |
| S2 | 16–20 dtk | Depan kedua toko | A H6 → H2, B H2 → H6, belum disahkan | Dua tanggal bertukar | Kartu dalam keadaan akhir |
| HITL | 20–24 dtk | Lebar dan diam | Setuju, Setuju, Sahkan; server memeriksa ulang | Centang satu per satu, status maju | Ketiga status tertulis |
| RESULT | 24–28 dtk | Depan Toko A | Kekurangan A 12 → 0, kelebihan rak B 6 → 0, 4 dari 4 aman | Mobil tiba dari gudang | Frame hasil dengan angka |

## Aturan isi

- Angka berasal dari `apps/web/src/lib/landing-scenarios.json` (keluaran simulator) dan diberi label data sintetis.
- Garis di S1 adalah data jadwal. Barang tidak pernah digambarkan berpindah antar toko.
- Mobil menunggu di dok gudang sampai persetujuan, dan baru tiba di Toko A pada RESULT.
- Animasi tidak pernah menjadi tanda pengesahan; status resmi hanya dari server.
- Ponsel: tiap adegan satu gambar diam dengan teks di atasnya, tanpa layar terkunci saat menggulir. Frame 4:5 dibuat saat produksi.

Replanning A–B ke A–C tidak masuk urutan ini; brief menempatkannya di bagian Teknologi sebagai UI interaktif.

## Cara produksi (perlu diputuskan)

Terukur di laptop pengembang (CPU, 1280×800, 24 sampel): sekitar 33 detik per frame.

| Opsi | Isi | Perkiraan render |
| --- | --- | --- |
| **A (disarankan)** | Gambar diam, gerak di peramban: zoom pelan, pudar silang, garis dan centang SVG | Hanya 6 gambar resolusi penuh |
| B | A ditambah satu klip pendek mobil tiba (±3 dtk, 72 frame) | ±40 menit pada 1280×800 |
| C | Film penuh 28 dtk, 24 fps (672 frame) | ±6 jam pada 1280×800, lebih lama di resolusi tinggi |

Higgsfield belum dipakai: akun yang login saat dicek tidak punya kredit.

## Membuat ulang

```powershell
$out = "$env:TEMP\repasok-sb"
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --factory-startup --python apps/web/assets-src/blender/storyboard.py -- --out $out --samples 24
python apps/web/assets-src/blender/flatten.py $out apps/web/assets-src/storyboard frame-
$env:NODE_PATH = "$PWD\apps\web\node_modules"; node apps/web/assets-src/storyboard/sheet.cjs
```
