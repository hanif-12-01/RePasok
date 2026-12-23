# Kontrak API v1 — RePasok (Draf Setup Awal)

*Sebelumnya bernama **TukarGiliran**.* Acuan sumber: **TukarGiliran / Draf Teknis 0.1**, halaman 8 dan 9.

Semua jalur aplikasi memakai awalan `/api/v1`. Saat ini **seluruh endpoint bisnis mengembalikan HTTP `501 Not Implemented`** dengan bentuk kesalahan standar sampai autentikasi, basis data, dan logika inti diimplementasikan.

Endpoint operasional non-bisnis:
- `GET /health` — mengembalikan status liveness proses API (`db_checked: false` pada tahap setup awal).

## Daftar Endpoint `/api/v1`

| Metode dan Jalur | Pengguna (Peran Sesi) | Status Sukses Target | Ringkasan Hasil Utama | Status Setup Awal |
| --- | --- | --- | --- | --- |
| `POST /api/v1/stocks` | Pemilik toko | `201` | Konfirmasi stok & picu cek ulang usulan terkait | Stub `501` |
| `POST /api/v1/slots` | Distributor | `201` | Tambah alokasi pengiriman tervalidasi | Stub `501` |
| `POST /api/v1/orders` | Distributor | `201` | Tambah pesanan tervalidasi pada slot tertentu | Stub `501` |
| `PATCH /api/v1/orders/{id}` | Pemilik data | `200` | Toko mengatur `opt_in`; distributor mengatur status label | Stub `501` |
| `GET /api/v1/orders` | Sesuai peran | `200` | Daftar pesanan dalam lingkup pemanggil | Stub `501` |
| `POST /api/v1/analyses` | Distributor | `202` | Antrekan `agent_job` (`job_id`) untuk `order_id` & tujuan | Stub `501` |
| `GET /api/v1/analyses/{id}` | Pemilik tugas | `200` | Tahap, log alat tersaring, alasan, `proposal_id` | Stub `501` |
| `POST /api/v1/analyses/{id}/cancel` | Distributor | `200` | Hentikan analisis sebelum usulan terbit | Stub `501` |
| `GET /api/v1/proposals/{id}` | Pihak terkait | `200` | Tanggal, dampak tersaring untuk toko, revisi, tenggat | Stub `501` |
| `POST /api/v1/proposals/{id}/publish` | Distributor | `200` | Buat `holds` dan undang kedua toko | Stub `501` |
| `POST /api/v1/proposals/{id}/decisions` | Toko yang diundang | `200` | Simpan `APPROVE` atau `REJECT` pada `revision` tertentu | Stub `501` |
| `POST /api/v1/proposals/{id}/commit` | Distributor | `200` | Verifikasi ulang, simulasi lokal, dan tukar dua slot atomik | Stub `501` |
| `GET /api/v1/proposals/{id}/history` | Pihak terkait | `200` | Riwayat peristiwa sesuai hak akses | Stub `501` |

## Celah Kontrak yang Masih Perlu Ditetapkan Tim

Endpoint berikut disebut tersirat oleh kebutuhan sesi & layar pada Draf Teknis 0.1 hlm. 2, 7, dan 11, tetapi belum terdaftar di tabel hlm. 8:
- Sesi autentikasi: mis. `POST /api/v1/auth/login`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me` (cookie `HttpOnly` + `Secure` + token CSRF).
- Pemasukan jawaban `WAITING_INPUT` dari layar Analisis/Kondisi toko (apakah lewat `POST /api/v1/stocks` saja atau endpoint klarifikasi terpisah).
- Daftar usulan/riwayat per toko tanpa mengetahui `proposal_id` terlebih dahulu (mis. `GET /api/v1/proposals`).

## Aturan Lintas-Endpoint

- **Identitas dari sesi saja:** Klien tidak boleh mengirim `role`, `store_id` milik pihak lain, atau `actor_id` untuk menentukan wewenang.
- **`Idempotency-Key` wajib** pada setiap `POST` dan `PATCH`. Kunci unik per `(actor_id, operation, idempotency_key)`. Jika isi payload berbeda dengan permintaan sebelumnya, balas `409`.
- **Format kesalahan standar:**

```json
{
  "code": "VERSION_CONFLICT",
  "message": "Penjelasan singkat tanpa membocorkan data pihak lain.",
  "trace_id": "req-..."
}
```

- **Kode status HTTP target:**
  - `401` — sesi tidak valid
  - `403` — aksi di luar peran
  - `404` — objek tidak ditemukan atau di luar lingkup (hindari bocoran eksistensi stok pihak lain)
  - `409` — benturan versi / `STALE` / isi `Idempotency-Key` berbeda
  - `410` — usulan kedaluwarsa (`EXPIRED`)
  - `422` — data tidak valid (stok negatif, kapasitas nol/kosong, satuan tidak valid, dll.)
  - `429` — pembatasan laju (rate limiting)
