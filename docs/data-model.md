# Model Data PostgreSQL & Konsistensi — RePasok (Draf Setup Awal)

*Sebelumnya bernama **TukarGiliran**.* Acuan sumber: **TukarGiliran / Draf Teknis 0.1**, halaman 7 dan 9.

Draf skema awal berada di `apps/api/app/models/entities.py` dan migrasi `apps/api/migrations/versions/0001_initial_schema.py`. **Migrasi ini belum dieksekusi ke PostgreSQL.**

## Entitas Minimum

| Tabel | Kolom Inti (selain `id`) | Aturan / Invarian Utama |
| --- | --- | --- |
| `memberships` | `user_id`, `distributor_id`, `store_id`, `role` | Menentukan pihak yang bertindak dari sesi. Distributor tidak boleh memberi suara atas nama toko. |
| `stock_heads` | `store_id`, `sku`, `current_snapshot_id`, `revision`, `updated_at` | Penunjuk versi aktif per `(store_id, sku)` untuk penguncian konsisten (`SELECT ... FOR UPDATE`). |
| `stock_snapshots` | `store_id`, `sku`, `available`, `capacity`, `daily_demand`, `measured_at`, `revision` | Riwayat append-only. `available >= 0`, `daily_demand >= 0`, `capacity > 0`. |
| `slots` | `distributor_id`, `route_id`, `service`, `eta_date`, `cutoff_at`, `cost_idr`, `revision` | Satu slot untuk satu pesanan; beberapa slot boleh berbagi `eta_date`. `cost_idr` rupiah bulat. |
| `orders` | `store_id`, `sku`, `qty`, `unit`, `slot_id`, `status`, `revision`, `opt_in`, `earliest`, `latest` | `qty > 0`. `slot_id` unik dengan constraint `DEFERRABLE` agar swap dua slot bisa dilakukan atomik dalam satu transaksi. |
| `agent_jobs` | `order_id`, `input_version`, `status`, `lease_until`, `attempts`, `trace_id`, `proposal_id` | Maks. satu tugas aktif per `(order_id, goal, input_version)`. Masa sewa pekerja 90 detik, maks. 1 pemulihan. |
| `agent_events` | `job_id`, `seq`, `step`, `input_version`, `tool`, `result_code`, `payload_redacted`, `occurred_at` | Urutan pemanggilan alat tersaring. Jangan simpan pesan mentah atau penalaran internal model. |
| `simulation_runs` | `job_id`, `pair_ids`, `snapshot_ids`, `slot_versions`, `policy_version`, `metrics`, `swap_class` | Append-only (hasil tidak ditimpa). Menyimpan proyeksi harian untuk kedua jadwal dan 4 skenario keterlambatan. |
| `proposals` | `run_id`, `revision`, `state`, `expires_at`, `published_at`, `created_by` | Status: `DRAFT`, `PENDING`, `READY`, `COMMITTED`, `REJECTED`, `EXPIRED`, `STALE`. |
| `holds` | `order_id`, `proposal_id`, `active`, `created_at`, `released_at` | Satu `order_id` hanya boleh masuk satu penahanan aktif (`partial unique index`). |
| `decisions` | `proposal_id`, `revision`, `party_id`, `choice`, `decided_at`, `actor_id` | Satu keputusan per `(proposal_id, revision, party_id)`. Distributor memberi keputusan terakhir saat commit. |
| `audit_events` | `trace_id`, `actor_id`, `action`, `subject`, `before`, `after`, `occurred_at` | Ditulis bersama transaksi perubahan. Akses `before`/`after` dibatasi sesuai peran. |
| `requests` | `actor_id`, `operation`, `idempotency_key`, `request_hash`, `status_code`, `response_body`, `created_at` | Menyimpan kunci pengulangan dan respons untuk replay aman. Unik per `(actor_id, operation, idempotency_key)`. |

## Aturan Waktu & Versi Input

- Simpan seluruh stempel waktu (`timestamptz`) dalam **UTC**.
- Hitung tanggal kalender lokal pada zona tujuan (contoh awal: `Asia/Makassar` untuk Kupang).
- Tolak analisis apabila:
  - `measured_at` berumur lebih dari **24 jam**,
  - `measured_at` berada di masa depan,
  - `capacity` belum diketahui/kosong,
  - konversi satuan (`unit`) belum disetujui.
- `input_version` memuat: ID kedua pesanan, revisi kedua pesanan dan kedua slot, dua ID `stock_snapshots`, tanggal dasar lokal, serta `policy_version`.

## Batas Waktu Usulan (`expires_at`)

`min(cutoff_at_A, cutoff_at_B, data_freshness_expiry, next_local_midnight, published_at + 30 menit)`

## Urutan Pengesahan di Server (Rencana Transaksi)

Kerangka layanan berada di `apps/api/app/services/proposal_workflow.py` (belum diimplementasikan):
1. Validasi sesi distributor dan `Idempotency-Key`.
2. Mulai transaksi; kunci sumber data dengan `SELECT ... FOR UPDATE` dalam urutan ID konsisten (termasuk baris `stock_heads` per `(store_id, sku)`).
3. Baca ulang input terkini, persetujuan kedua toko, `holds`, dan batas waktu. Hitung ulang simulasi lokal tanpa memanggil model. Jika berubah, tandai `STALE`, lepas `holds` dalam transaksi sah, lalu kembalikan `409`.
4. Jika valid: `SET CONSTRAINTS ... DEFERRED` untuk unique `orders.slot_id`, tukar kedua `slot_id`, naikkan `revision`, catat keputusan distributor, `audit_events`, status `COMMITTED`, respons idempotency, dan lepaskan `holds`.
5. Jangan memanggil layanan eksternal selama baris database terkunci.
