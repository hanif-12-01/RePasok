# Aset 3D landing page

Sejak 24 Desember 2026 adegan 3D di `/` disusun dari model dan tekstur realistis buatan pihak ketiga, digabung dengan
bangunan yang dibentuk oleh skrip Blender kami (`apps/web/assets-src/blender/realistic.py`). Bangunan, papan nama,
jalan, dan tata letak dibuat oleh skrip; benda pada tabel di bawah bukan karya kami.

## Model berlisensi CC BY 4.0 (nama pembuat wajib tampil)

Lisensi: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Namanya tampil di kaki halaman. Yang diubah pada
semua model: ukuran, jumlah segitiga, dan tekstur (dikecilkan, sebagian diwarnai ulang atau dihapus mereknya).
Berkasnya diambil dari kumpulan Objaverse di Hugging Face, yang memuat ulang model Sketchfab.

| Benda | Judul asli | Pembuat |
| --- | --- | --- |
| Truk | ['90 Light Commercial Truck - Low poly model](https://sketchfab.com/3d-models/90-light-commercial-truck-low-poly-model-663a0953c038434a918cb85725c88ffa) | Daniel Zhabotinsky |
| Kardus | [Set of Cardboard Boxes](https://sketchfab.com/3d-models/set-of-cardboard-boxes-8986ba512f704ac5b253286a0d1ad8bb) | NotAnotherApocalypticCo. |
| Tabung gas | [Gas Bottles Set](https://sketchfab.com/3d-models/gas-bottles-set-d671d93577b546b3bc8eda586ee75b31) | Gamefruit |
| Palet | [Wooden Pallets](https://sketchfab.com/3d-models/wooden-pallets-dba5c00928cd400796d9f6fffdd724b3) | Erroratten |
| Troli | [Platform Trolley](https://sketchfab.com/3d-models/platform-trolley-fcedc57affa34dba9870cefd9668e8fe) | louis-muir |
| Peti buah | [Lowpoly Fruit Seller Set (Bangkok Cityscene)](https://sketchfab.com/3d-models/lowpoly-fruit-seller-set-bangkok-cityscene-3020e2e3f8b442c6b34cc93a1d8a51e3) | ArneDC |
| Pohon mangga | [Mango Tree](https://sketchfab.com/3d-models/mango-tree-4b186052228d43d8b3fbb63213677de8) | stealth86 |

## Aset CC0 dari Poly Haven (atribusi tidak wajib)

- Model: `plastic_monobloc_chair_01`, `potted_plant_04`, `exterior_aircon_unit`, `old_tyre`, `metal_trash_can`, `cement_bag`.
- Tekstur: `asphalt_02`, `interlocking_concrete_pavers`, `concrete_floor_worn_001`, `large_floor_tiles_02`,
  `brown_mud_02`, `leafy_grass`, `painted_plaster_wall`, `corrugated_iron_02`, `corrugated_iron_03`,
  `box_profile_metal_sheet`, `painted_metal_shutter`, `plywood`.
- Cahaya langit: `kloofendal_48d_partly_cloudy_puresky`.

## Berkas di `apps/web/public/landing/v3/`

| Berkas | Isi | Ukuran |
| --- | --- | --- |
| `network.glb` | Seluruh adegan, sekitar 112 ribu segitiga (Draco, tekstur WebP) | 4,2 MB |
| `ao.webp` | Bayangan sudut yang dihitung di Blender | 0,2 MB |
| `langit.hdr` | Pencahayaan dan pantulan | 0,1 MB |
| `poster-desktop.webp`, `poster-mobile.webp`, `posters.json` | Gambar diam sebelum 3D siap, beserta titik label | 0,3 MB |
| `closing.webp` | Gambar penutup, dirender di Blender | 0,2 MB |

Ponsel dan perangkat hemat data mulai dari gambar diam; model 4,2 MB baru diunduh bila pengguna menekan `Aktifkan 3D`.

## Membuat ulang

Aset sumber yang belum diolah tidak ikut di repositori. Susun dulu di satu folder: `model/` (tujuh GLB di atas),
`ph/` dan `tex/` (Poly Haven), lalu jalankan dari `apps/web`:

```powershell
$blender = "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
python assets-src/blender/textures.py $aset
& $blender --background --factory-startup --python assets-src/blender/realistic.py -- --assets $aset --glb network.glb --ao ao.png --closing closing.png
node assets-src/poster.cjs http://localhost:3000 $hasil
```

Simpan `ao.png` dan semua gambar sebagai WebP di folder `v3/`. `network.glb` dan `ao.png` harus selalu berasal dari satu
kali ekspor. Jalankan `poster.cjs` lagi setiap kali model, kamera, atau cahaya berubah.
