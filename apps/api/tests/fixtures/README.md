# Fixtures Pengujian

Berkas pendamping **`TukarGiliran-Uji-Stok.json`** yang dirujuk pada **Draf Teknis 0.1 hlm. 10** (24 kombinasi permintaan, 192 skenario, 384 proyeksi toko: 9 `PASS`, 3 `FRAGILE`, 12 `FAIL`) **belum tersedia di repositori ini**.

Sengaja **tidak** dibuat file JSON tiruan agar tim tidak keliru menganggap data buatan sebagai acuan terverifikasi. Saat berkas resmi tersedia, letakkan di folder ini sebagai:

```text
apps/api/tests/fixtures/TukarGiliran-Uji-Stok.json
```

Lalu aktifkan kembali tes pada `apps/api/tests/unit/test_simulation_scenarios.py`.
Label hasil acuan wajib disimpan hanya pada berkas data uji, terpisah dari masukan model.
