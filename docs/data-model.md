# Model Data PostgreSQL & Konsistensi — RePasok

*Sebelumnya bernama **TukarGiliran**.* Acuan sumber: **TukarGiliran / Draf Teknis 0.1**, halaman 7 dan 9. Isi di bawah mengikuti kode per **24 Desember 2026**.

Skema ada di `apps/api/app/models/entities.py` dan dua migrasi Alembic:

| Revisi | Isi |
| --- | --- |
| `0001_initial_schema` | Seluruh tabel, constraint, dan indeks |
| `0002_worker_grants` | Role `repasok_worker` (dibuat `NOLOGIN` bila belum ada) dan hak tabelnya |

Keduanya sudah dijalankan pada PostgreSQL 17 (tes integrasi dan Docker Compose). `0001` diubah langsung di tempat karena draf lamanya belum pernah dieksekusi; mulai sekarang perubahan skema harus lewat revisi baru.

## Tabel

| Tabel | Kolom inti (selain `id`) | Aturan / invarian |
| --- | --- | --- |
| `users` | `username`, `password_hash`, `created_at` | `username` unik. Sandi di-hash dengan `scrypt` (stdlib). |
| `sessions` | `token_hash` (kunci utama), `user_id`, `csrf_token`, `expires_at`, `created_at` | Hanya hash token yang disimpan. |
| `memberships` | `user_id`, `distributor_id`, `store_id`, `role`, `created_at` | `role` `DISTRIBUTOR`/`STORE`. Unik per `(user_id, distributor_id, store_id)` dengan `NULLS NOT DISTINCT`. |
| `stock_heads` | `store_id`, `sku`, `current_snapshot_id`, `revision`, `updated_at` | Penunjuk snapshot aktif, unik per `(store_id, sku)`; baris ini yang dikunci saat menulis stok. |
| `stock_snapshots` | `store_id`, `sku`, `available`, `capacity`, `daily_demand`, `unit`, `measured_at`, `revision`, `created_at` | Append-only. `available ≥ 0`, `daily_demand ≥ 0`, `capacity > 0`; unik per `(store_id, sku, revision)`. |
| `slots` | `distributor_id`, `route_id`, `service`, `eta_date`, `cutoff_at`, `cost_idr`, `revision` | `cost_idr` rupiah bulat ≥ 0. |
| `orders` | `store_id`, `sku`, `qty`, `unit`, `slot_id`, `status`, `revision`, `opt_in`, `earliest`, `latest` | `qty > 0`, `earliest ≤ latest`. `slot_id` unik dengan constraint `DEFERRABLE` agar dua slot bisa ditukar atomik. |
| `agent_jobs` | `order_id`, `goal`, `input_version`, `status`, `lease_until`, `attempts`, `trace_id`, `proposal_id`, `result_code`, `created_at` | Indeks unik parsial: maks. satu tugas aktif (`QUEUED`/`RUNNING`/`WAITING_INPUT`) per `(order_id, goal, input_version)`. |
| `agent_events` | `job_id`, `seq`, `stage`, `input_version`, `tool`, `result_code`, `payload_redacted`, `occurred_at` | Unik per `(job_id, seq)`. Tanpa pesan mentah atau penalaran model. (Draf menyebut `step`; kode memakai `stage`.) |
| `input_requests` | `job_id`, `store_id`, `field`, `reason_code`, `created_at`, `answered_at` | Pertanyaan data untuk tugas `WAITING_INPUT`. |
| `simulation_runs` | `job_id`, `pair_ids`, `snapshot_ids`, `slot_versions`, `policy_version`, `input_version`, `metrics`, `swap_class`, `created_at` | Append-only. `swap_class` `PASS`/`FRAGILE`/`FAIL`. |
| `proposals` | `run_id`, `revision`, `state`, `expires_at`, `published_at`, `created_by`, `created_at` | `DRAFT`, `PENDING`, `READY`, `COMMITTED`, `REJECTED`, `EXPIRED`, `STALE`. |
| `holds` | `order_id`, `proposal_id`, `active`, `created_at`, `released_at` | Satu penahanan aktif per `order_id` (indeks unik parsial). |
| `decisions` | `proposal_id`, `revision`, `party_id`, `choice`, `decided_at`, `actor_id` | `APPROVE`/`REJECT`; satu per `(proposal_id, revision, party_id)`. |
| `audit_events` | `trace_id`, `actor_id`, `action`, `subject`, `before`, `after`, `occurred_at` | Disiapkan untuk pengesahan. |
| `requests` | `actor_id`, `operation`, `idempotency_key`, `request_hash`, `status_code`, `response_body`, `created_at` | Replay aman; unik per `(actor_id, operation, idempotency_key)`. |

**Ada di skema tetapi belum dipakai aplikasi:** `decisions` dan `audit_events` belum pernah ditulis; `holds` hanya pernah dilepas (belum ada kode yang membuatnya).

Bentuk JSON pada `simulation_runs` yang ditulis pekerja:

- `pair_ids`: `{"order_ids": [...], "order_revisions": {order_id: revisi}}`
- `snapshot_ids` dan `slot_versions`: `{order_id: nilai}`
- `metrics`: proyeksi `baseline` dan `proposed`, serta `base_date` dan `reason_code`

## Aturan Waktu dan Versi

- Seluruh stempel waktu `timestamptz`, dikirim API dalam UTC.
- Tanggal kalender lokal dihitung pada `DEFAULT_TIMEZONE` (`Asia/Makassar`).
- Data stok tidak dipakai agen bila berumur lebih dari 24 jam, di masa depan, tidak ada, atau satuannya berbeda dengan pesanan.

Ada **dua** versi data yang berbeda:

| Versi | Disimpan di | Isi |
| --- | --- | --- |
| Tugas (awalan `o1:`) | `agent_jobs.input_version` | Hanya pesanan jangkar: ID, revisi pesanan, slot dan revisinya, ID snapshot stok, tanggal lokal, `policy_version` |
| Pasangan (awalan `v1:`) | `simulation_runs.input_version` | Kedua pesanan: ID, revisi pesanan & slot, dua ID snapshot, tanggal lokal, `policy_version` |

## Akses Database per Proses

| Proses | Akun | Hak |
| --- | --- | --- |
| `api`, migrasi, seed | `repasok_admin` (superuser lokal) | Penuh. **Perlu dipisah sebelum rilis.** |
| `worker` | `repasok_worker` | Lihat di bawah |

Hak `repasok_worker` (migrasi `0002`):

- `SELECT`: `orders`, `slots`, `stock_heads`, `stock_snapshots`, `holds`, `proposals`, `simulation_runs`, `agent_jobs`, `agent_events`.
- `INSERT`: `agent_events`, `simulation_runs`, `proposals`, `input_requests`.
- `UPDATE` kolom `status`, `attempts`, `lease_until`, `proposal_id`, `result_code` pada `agent_jobs`.
- `UPDATE (updated_at)` pada `stock_heads` — tidak pernah ditulis; diperlukan PostgreSQL untuk `SELECT ... FOR SHARE`.
- Tidak ada akses ke `users`/`sessions`, dan tidak ada hak tulis pada `orders`/`slots`.

Batasan: hak tabel tidak bisa memaksa `proposals.state = 'DRAFT'` saat `INSERT`; itu hanya dijaga oleh kode pekerja.

Role diberi `LOGIN` dan sandi oleh `infra/postgres/init/01-worker-role.sh`, yang hanya berjalan saat volume database **pertama kali** dibuat.

## Status Usulan

- Pekerja membuat `DRAFT`. Distributor menerbitkannya (`PENDING`, dua baris `holds`), kedua toko memutuskan (`READY` atau `REJECTED`), lalu distributor mengesahkan (`COMMITTED`).
- Perubahan stok/pesanan menandai `DRAFT`/`PENDING`/`READY` menjadi `STALE`.
- `EXPIRED` ditandai saat usulan diakses; tidak ada proses berkala.

Batas `expires_at` (`app/domain/versioning.py`, diisi saat terbit):

`min(cutoff_at_A, cutoff_at_B, data_freshness_expiry, next_local_midnight, published_at + 30 menit)`

## Urutan Pengesahan di Server

`apps/api/app/services/proposal_workflow.py`:

1. Validasi sesi distributor, CSRF, dan `Idempotency-Key`.
2. Kunci dalam urutan tetap: `stock_heads` (`FOR SHARE`), `orders` menurut ID (`FOR NO KEY UPDATE`), `slots` (`FOR SHARE`), lalu `proposals` (`FOR UPDATE`).
3. Baca ulang batas waktu, persetujuan kedua toko, `holds`, dan input; hitung ulang kelayakan dan simulasi tanpa model. Bila berubah, tandai `STALE`, lepas `holds`, antrekan ulang, balas `409`.
4. Bila valid: `SET CONSTRAINTS ... DEFERRED`, tukar kedua `slot_id`, naikkan `revision`, catat keputusan distributor dan `audit_events`, status `COMMITTED`, lepaskan `holds`.
5. Jangan memanggil layanan eksternal selama baris terkunci.

Diuji di `tests/integration/test_proposals.py`, termasuk dua pengesahan bersamaan dan kegagalan setelah pembaruan pertama.
