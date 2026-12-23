# Agen AI & Mesin Simulasi Deterministik — RePasok (Draf Setup Awal)

*Sebelumnya bernama **TukarGiliran**.* Acuan sumber: **TukarGiliran / Draf Teknis 0.1**, halaman 4, 5, 6, 10, dan 11.

## 1. Simulasi Deterministik (`apps/api/app/domain/`)

Seluruh modul domain adalah **fungsi Python murni tanpa dependensi eksternal dan tanpa pemanggilan model**. Saat ini modul berisi kontrak tipe, tanda tangan fungsi, dokumentasi rumus, dan stub `NotImplementedError`.

### Konvensi Harian (Horizon 7 Hari)

Kiriman tiba **setelah** penjualan harian:

```text
terpenuhi              = min(stok_awal_hari, kebutuhan)
kurang                 = kebutuhan - terpenuhi
stok_akhir             = stok_awal_hari - terpenuhi + kiriman_hari_ini
lebih                  = max(0, stok_akhir - kapasitas)
stok_awal_hari_berikut = stok_akhir
```

- Akumulasi `kurang` selama 7 hari menjadi total kekurangan (`lost`).
- Hitung puncak `lebih` tanpa memangkas `stok_akhir` pada batas kapasitas (`excess`).
- Uji 4 skenario keterlambatan per jadwal (awal & usulan): `(0, 0)`, `(1, 0)`, `(0, 1)`, `(1, 1)` hari.

### Kelas Hasil

- `FAIL`: Jadwal usulan normal saja sudah menimbulkan kekurangan atau kelebihan kapasitas di salah satu toko.
- `FRAGILE`: Jadwal usulan normal aman, tetapi minimal satu skenario terlambat 1 hari gagal.
- `PASS`: Keempat skenario usulan aman untuk kedua toko, **dan** minimal satu skenario awal memiliki risiko nyata, serta seluruh syarat operasional terpenuhi.

### Urutan Peringkat Kandidat `PASS`

1. Penurunan total kekurangan pada jadwal normal (terbesar dulu).
2. Penurunan jumlah puncak kelebihan kapasitas tiap toko (terbesar dulu).
3. Batas perubahan (`cutoff_at`) paling awal.
4. ID pesanan terkecil.

## 2. Berkas Uji Pendamping yang Belum Tersedia

Draf Teknis 0.1 hlm. 10 merujuk ke berkas pendamping **`TukarGiliran-Uji-Stok.json`** (24 kombinasi permintaan, 192 skenario, 384 proyeksi toko: 9 `PASS`, 3 `FRAGILE`, 12 `FAIL`).
Berkas tersebut **belum tersedia di repositori ini** dan sengaja **tidak** direkonstruksi/dikarang pada tahap setup awal. Lihat `apps/api/tests/fixtures/README.md`.

## 3. Agen AI (`apps/api/app/agent/`)

Target SDK: `google-genai` (Google Gen AI SDK untuk Python) dengan **eksekusi fungsi manual** (`GEMINI_MODEL=gemini-3.6-flash` sebagai kandidat uji, belum tervalidasi aksesnya).

### 7 Alat yang Didaftarkan ke Model

| Nama Alat | Argumen Model | Efek Terbatas di Server |
| --- | --- | --- |
| `read_case` | `order_ref` | Membaca tujuan, status, kelengkapan, batas perubahan (terikat lingkup tugas) |
| `request_input` | `field`, `reason_code` | Menandai `WAITING_INPUT`, melepaskan worker, menunggu form terverifikasi |
| `find_candidates` | `order_ref` | Mengembalikan kode kandidat lolos syarat operasional + alasan agregat gugur |
| `simulate_pair` | `candidate_ref` | Menjalankan simulasi lokal; mengembalikan `run_ref`, `swap_class`, `reason_code`, `can_draft` |
| `rank_candidates` | `run_refs` | Memastikan semua kandidat sudah diuji/tersisih lalu mengembalikan peringkat |
| `create_draft` | `run_ref` | Memeriksa ulang versi/peringkat/kelayakan; menyimpan draf internal sekali |
| `close_case` | `reason_code` | Menutup analisis tanpa perubahan jika tidak ada kandidat aman / awal sudah aman |

### Alat yang Dilarang untuk Model

Tidak boleh didaftarkan: menyetujui (`approve`/`decide`), menukar alokasi (`commit`/`swap`), membayar (`pay`), dan mengirim pesan keluar (`notify`/`send_message`).

### Batas Penghentian & Pemulihan

- `MAX_CANDIDATES = 2`
- `MAX_TOOL_CALLS = 10`
- `MAX_ACTIVE_SECONDS = 60` (tidak menghitung waktu tunggu manusia `WAITING_INPUT`)
- Jika batas tercapai sebelum tuntas: tandai status `INCOMPLETE`
- `WORKER_LEASE_SECONDS = 90`
- `MAX_RECOVERY_ATTEMPTS = 1` (dengan `input_version` yang sama; jika data berubah, buat job baru)
- Hasil pemutaran ulang (replay/mock) **tidak boleh** dilabeli sebagai eksekusi model langsung.
