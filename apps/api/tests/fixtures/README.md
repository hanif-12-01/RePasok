# Fixtures Pengujian

**`TukarGiliran-Uji-Stok.json`** (Draf Teknis 0.1 hlm. 10): 24 kombinasi permintaan, 192 skenario, 384 proyeksi toko, dengan 9 `PASS`, 3 `FRAGILE`, dan 12 `FAIL`. Seluruh datanya sintetis.

Dipakai oleh `apps/api/tests/unit/test_simulation_scenarios.py`. Fixture ini hanya menguji proyeksi stok dan kelas hasil; penyaringan kelayakan, peringkat, dan versi data diuji terpisah di `test_domain_logic.py`.

Label hasil acuan hanya disimpan di berkas data uji, terpisah dari masukan model.
