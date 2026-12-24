# Landing page 3D stills

> Halaman kini memakai `realistic.py` dan `textures.py`; cara menjalankan dan sumber asetnya ada di
> `docs/landing-aset.md`. `realistic.py` masih mengimpor posisi kardus dari `network.py` dan `hero.py`, jadi keduanya
> jangan dihapus. Keterangan di bawah menggambarkan versi sebelumnya.

Original miniature world (distributor warehouse, shops A, B, C, two vans), modelled entirely in
`render.py`. No external assets, textures, HDRIs or add-ons.

Needs Blender 5.3 and a Python with Pillow and numpy. From the repository root (PowerShell):

```powershell
$blender = "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
$scratch = "$env:TEMP\repasok-render"

& $blender --background --factory-startup --python apps/web/assets-src/blender/render.py -- --out $scratch
python apps/web/assets-src/blender/post.py --in $scratch --out $scratch/webp --preview
```

Draft pass: add `--scale 0.5 --samples 24`. One shot only: `--shot store-a-low`
(names: `hero-desktop`, `hero-mobile`, `store-a-low`, `store-b-stocked`).
**Not used by the page any more:** every image and model on the page comes from `network.py` below. Write a pass to a
scratch folder instead of `public/landing`.
A full pass runs on CPU and takes a few minutes per hero image. `--anchors-only` recomputes the label
points without rendering (same `--out`, then run `post.py`).

## Outputs

| File | Size | Content |
|---|---|---|
| `hero-desktop.webp` | 1600x1000 | whole network |
| `hero-mobile.webp` | 900x1125 | same world, higher camera; left and right platform tips trimmed |
| `store-a-low.webp` | 1200x900 | shop A (mint awning), nearly empty shelves |
| `store-b-stocked.webp` | 1200x900 | shop B (forest awning), well-stocked shelves |
| `anchors.json` | | label points just above each roof at its centre, fractions of width/height, y from the top; place a label with its bottom centre on the point |

Shop C has a charcoal and ivory striped awning.

The images have a transparent background and a baked soft shadow, meant for a `#F7F8F3` page.
View transform is Standard. The mint dashed lines are an information overlay, not a route for goods.
`anchors.json` is rewritten from the camera projection on every hero render, so re-run both steps
after moving a building or a camera.

## Panggung hero V3 (`network.py`)

Model interaktif dan posternya berasal dari satu skrip, jadi keduanya selalu cocok:

```powershell
& $blender --background --factory-startup --python apps/web/assets-src/blender/network.py -- --glb apps/web/public/landing/v3/network.glb
& $blender --background --factory-startup --python apps/web/assets-src/blender/network.py -- --still $scratch
```

`--still` menulis `stage-desktop.png`, `stage-mobile.png`, `closing.png`, dan titik label `.json`. Simpan PNG sebagai
`public/landing/v3/poster-{desktop,mobile}.webp` dan `closing.webp` (kualitas 86), lalu gabungkan titiknya ke
`posters.json` (`x`, `y` = titik label; `cx`, `cy` = titik tengah untuk zoom poster).

Isi GLB yang dipakai kode: `STOCK_A/B/C` membawa daftar posisi kardus (`slots`) dan jumlah tampilan hero (`base`),
`CARTON` adalah satu kardus yang digandakan di peramban, `VAN` punya anak `WHEEL_F` dan `WHEEL_R`.
Kamera poster harus sama dengan `VIEWS` di `src/components/landing/network.ts`.
