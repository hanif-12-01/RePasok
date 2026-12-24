# Kontrak API v1 — RePasok

*Sebelumnya bernama **TukarGiliran**.* Acuan sumber: **TukarGiliran / Draf Teknis 0.1**, halaman 8 dan 9. Isi di bawah mengikuti kode per **24 Desember 2026**.

Semua jalur aplikasi memakai awalan `/api/v1`. **Autentikasi, stok, slot, toko, pesanan, dan analisis sudah diimplementasikan.** Seluruh endpoint usulan (`/proposals/*`) **belum** dibuat dan mengembalikan `501 Not Implemented`.

Endpoint operasional di luar awalan: `GET /health` — liveness proses API (`db_checked: false`; tidak memeriksa database).

## Daftar Endpoint

| Metode dan jalur (tanpa `/api/v1`) | Peran | Sukses | Ringkasan | Status |
| --- | --- | --- | --- | --- |
| `POST /auth/login` | Tanpa sesi | `200` | Masuk dan buat sesi cookie | Ada |
| `GET /auth/me` | Semua | `200` | Identitas sesi aktif | Ada |
| `POST /auth/logout` | Semua | `204` | Akhiri sesi | Ada |
| `GET /stocks` | Toko | `200` | Stok terkini toko sendiri | Ada |
| `POST /stocks` | Toko | `201` | Konfirmasi stok (snapshot baru) | Ada |
| `GET /slots` | Distributor | `200` | Daftar slot milik distributor | Ada |
| `POST /slots` | Distributor | `201` | Tambah slot pengiriman | Ada |
| `GET /stores` | Distributor | `200` | ID toko dalam lingkup distributor | Ada |
| `GET /orders` | Sesuai peran | `200` | Pesanan dalam lingkup pemanggil | Ada |
| `POST /orders` | Distributor | `201` | Tambah pesanan pada slot kosong | Ada |
| `PATCH /orders/{id}` | Toko / Distributor | `200` | Toko mengatur `opt_in`; distributor mengatur status label | Ada |
| `POST /analyses` | Distributor | `202` | Antrekan tugas analisis | Ada |
| `GET /analyses/{id}` | Distributor pemilik | `200` | Status, tahap, log alat, alasan, `order_id`, `proposal_id`, `proposal_state` | Ada |
| `POST /analyses/{id}/cancel` | Distributor | `200` | Hentikan analisis | Ada |
| `GET /proposals/{id}` | Pihak terkait | `200` | Ringkasan usulan | **`501`** |
| `POST /proposals/{id}/publish` | Distributor | `200` | Buat `holds`, undang toko | **`501`** |
| `POST /proposals/{id}/decisions` | Toko diundang | `200` | `APPROVE` / `REJECT` pada `revision` | **`501`** |
| `POST /proposals/{id}/commit` | Distributor | `200` | Verifikasi ulang dan tukar dua slot | **`501`** |
| `GET /proposals/{id}/history` | Pihak terkait | `200` | Riwayat peristiwa | **`501`** |

Endpoint `501` belum memeriksa sesi (yang `POST` sudah menolak permintaan tanpa `Idempotency-Key` dengan `422`).

## Autentikasi dan Header

- **Cookie sesi:** `repasok_session`, `HttpOnly`, `SameSite=Lax`, berlaku 8 jam. Flag `Secure` aktif bila `APP_ENV` **bukan** `local`, sehingga di luar lokal wajib memakai HTTPS. Database hanya menyimpan hash token.
- **`X-CSRF-Token`:** wajib pada setiap mutasi selain login. Nilainya `csrf_token` dari respons login atau `GET /auth/me`.
- **`Idempotency-Key`:** wajib pada `POST`/`PATCH` bisnis (maks. 128 karakter). Login dan logout tidak memerlukannya.
  - Unik per `(actor_id, operation, idempotency_key)`. ID pada jalur URL ikut dihitung dalam hash permintaan.
  - Kunci sama + isi sama → respons tersimpan diputar ulang. Kunci sama + isi berbeda → `409 IDEMPOTENCY_KEY_REUSED`.
  - Respons galat tidak disimpan.
- **Identitas dari sesi saja:** `role`, `store_id` pelaku, dan `distributor_id` tidak pernah diambil dari body.
- **CORS:** hanya origin pada `ALLOWED_ORIGINS`.

### Bentuk respons sesi

`POST /auth/login` menerima `{"username", "password"}` (JSON). Respons login dan `GET /auth/me`:

```json
{
  "user_id": "user-toko_a",
  "role": "STORE",
  "store_id": "store-a",
  "distributor_id": "dist-demo",
  "csrf_token": "..."
}
```

`role` bernilai `DISTRIBUTOR` (dengan `store_id: null`) atau `STORE`. Salah nama atau sandi → `401 INVALID_CREDENTIALS`.

## Bentuk Data

Stempel waktu dikirim dalam UTC. Tanggal berformat `YYYY-MM-DD`.

### Stok

`POST /stocks` menerima `{sku, available ≥ 0, capacity > 0, daily_demand ≥ 0, unit, measured_at}`.

- `measured_at` wajib menyertakan zona waktu. Sampai 60 detik di depan jam server dipotong ke waktu server; lebih dari itu → `422 MEASURED_AT_IN_FUTURE`.
- Pengukuran berumur lebih dari 24 jam tetap diterima, tetapi `is_fresh: false`.

`GET /stocks` mengembalikan `{items: [...]}`; tiap item (juga respons `POST`): `id` (ID snapshot), `store_id`, `sku`, `available`, `capacity`, `daily_demand`, `unit`, `measured_at`, `revision`, `is_fresh`.

### Slot dan toko

- `POST /slots` menerima `{route_id, service, eta_date, cutoff_at, cost_idr ≥ 0}`; respons menambahkan `id`, `distributor_id`, `revision`.
- `GET /slots` → `{items: [...]}` dengan kolom yang sama ditambah `order_id` (`null` bila slot kosong).
- `GET /stores` → `{items: [{store_id}]}`.

### Pesanan

- `POST /orders` menerima `{store_id, sku, qty > 0, unit, slot_id, earliest, latest}`. Pesanan baru berstatus `ALLOCATED` dengan `opt_in: false`. Slot terpakai → `409 SLOT_TAKEN`; `earliest > latest` → `422 INVALID_WINDOW`; toko atau slot di luar lingkup → `404`.
- `GET /orders` → `{items: [...]}`; tiap item: `id`, `store_id`, `sku`, `qty`, `unit`, `status`, `revision`, `opt_in`, `earliest`, `latest`, `slot{id, route_id, service, eta_date, cutoff_at, cost_idr, revision}`.
- `PATCH /orders/{id}` menerima `{opt_in?, label_status?, expected_revision}`.
  - Toko hanya boleh `opt_in`; distributor hanya `label_status` (`ALLOCATED`, `PAID`, `LABELED`, `LOADED`). Selain itu `403`.
  - Revisi tidak cocok → `409 VERSION_CONFLICT`. Revisi naik hanya bila nilainya benar-benar berubah.

Yang **belum** divalidasi server: urutan transisi status label (status boleh mundur), `cutoff_at` terhadap waktu sekarang/`eta_date`, `eta_date` terhadap `earliest`–`latest`, dan kesamaan `unit` pesanan dengan stok.

### Analisis

- `POST /analyses` menerima `{order_id, goal}` → `{job_id, status}`. Bila sudah ada tugas aktif identik (pesanan, tujuan, versi data), tugas itu yang dikembalikan. `goal` tidak pernah dikirim ke model.
- `GET /analyses/{id}`:

```json
{
  "job_id": "job-...",
  "order_id": "PO-A",
  "status": "RUNNING",
  "stage": "CANDIDATES",
  "tools": [{"seq": 1, "tool": "read_case", "result_code": "OK", "occurred_at": "..."}],
  "reason_code": null,
  "proposal_id": null,
  "proposal_state": null
}
```

  - `proposal_state`: status usulan saat ini (mis. `DRAFT` atau `STALE`); tugas yang sudah selesai tidak berubah statusnya.
  - `status`: `QUEUED`, `RUNNING`, `WAITING_INPUT`, `COMPLETED`, `CLOSED`, `INCOMPLETE`, `FAILED`, `CANCELLED`.
  - `stage` diambil dari peristiwa terakhir (`START`, `NEEDS_INPUT`, `CASE_READ`, `CANDIDATES`, `SIMULATING`, `RANKED`), atau `null`.
  - `tools` hanya memuat 7 alat agen; nomor `seq` bisa berlompatan karena baris internal disaring.
  - `reason_code`: `DRAFT_CREATED`, `INPUT_REQUESTED`, `BASELINE_ALREADY_SAFE`, `NO_ELIGIBLE_CANDIDATE`, `NO_SAFE_CANDIDATE`, `SUPERSEDED_BY_NEW_DATA`, `INPUT_CHANGED`, `ORDER_NOT_FOUND`, `TIME_LIMIT`, `TOOL_LIMIT`, `CANDIDATE_LIMIT`, `MODEL_UNAVAILABLE`, `MODEL_NO_TOOL_CALL`, `INTERNAL_ERROR`, `RECOVERY_EXHAUSTED`.
- `POST /analyses/{id}/cancel` → bentuk yang sama. Tugas yang sudah selesai → `409 JOB_NOT_CANCELLABLE`; membatalkan tugas yang sudah `CANCELLED` tetap `200`.
- Toko mendapat `403`; distributor lain mendapat `404`.

### Usulan (rancangan, endpoint masih `501`)

Bentuk berikut sudah ada di `apps/api/app/schemas/contracts.py`, tetapi belum dipakai untuk menghasilkan respons.

| Endpoint | Body permintaan | Respons yang direncanakan |
| --- | --- | --- |
| `GET /proposals/{id}` | — | `{proposal_id, revision, state, expires_at, my_impact}` |
| `POST /proposals/{id}/publish` | **belum ditetapkan** | **belum ditetapkan** |
| `POST /proposals/{id}/decisions` | `{revision, choice: "APPROVE" \| "REJECT"}` | `{proposal_id, revision, state, my_choice}` |
| `POST /proposals/{id}/commit` | `{revision}` | **belum ditetapkan** |
| `GET /proposals/{id}/history` | — | **belum ditetapkan** |

Isi `my_impact` per peran juga belum ditetapkan.

## Efek Samping Perubahan Data

Dijalankan dalam transaksi yang sama dengan perubahannya.

**`POST /stocks`:**
1. Pertanyaan data terbuka (`input_requests`) untuk toko + SKU itu ditandai terjawab. Tugas yang menunggunya menjadi `CLOSED` / `SUPERSEDED_BY_NEW_DATA` dan tugas baru diantrekan. Respons tugas lama **tidak** memuat ID tugas baru.
2. Usulan `DRAFT`/`PENDING`/`READY` yang dihitung dari snapshot toko + SKU itu menjadi `STALE`, `holds` dilepas, dan pesanan jangkarnya diantrekan ulang.

**`PATCH /orders/{id}`** (bila nilai berubah): usulan terbuka yang memuat pesanan itu menjadi `STALE` dengan akibat yang sama.

## Format dan Kode Kesalahan

```json
{ "code": "VERSION_CONFLICT", "message": "Pesan dalam Bahasa Indonesia.", "trace_id": "req-..." }
```

| HTTP | `code` |
| --- | --- |
| `401` | `UNAUTHORIZED`, `INVALID_CREDENTIALS` |
| `403` | `CSRF_INVALID`, `FORBIDDEN` |
| `404` | `NOT_FOUND` (termasuk objek di luar lingkup) |
| `405` | `METHOD_NOT_ALLOWED` |
| `409` | `VERSION_CONFLICT`, `IDEMPOTENCY_KEY_REUSED`, `SLOT_TAKEN`, `JOB_NOT_CANCELLABLE` |
| `422` | `VALIDATION_ERROR`, `INVALID_WINDOW`, `MEASURED_AT_IN_FUTURE` |
| `500` | `INTERNAL_ERROR` |
| `501` | `NOT_IMPLEMENTED` |
| `503` | `SERVICE_UNAVAILABLE` (database tidak tersedia) |

`410` (usulan kedaluwarsa) dan `429` (pembatasan laju) ditargetkan Draf Teknis, tetapi belum ada yang menghasilkannya; **rate limiting belum dibuat**.

## Celah Kontrak yang Masih Terbuka

- Daftar usulan per toko/distributor tanpa mengetahui `proposal_id` (mis. `GET /api/v1/proposals`).
- Penunjuk dari tugas yang digantikan ke tugas penggantinya.
- Pendaftaran akun dan penggantian sandi (akun saat ini hanya dari seed demo).
