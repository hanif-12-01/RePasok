# Arsitektur Aplikasi — RePasok

*Sebelumnya bernama **TukarGiliran**.* Acuan sumber: **TukarGiliran / Draf Teknis 0.1**, halaman 3, 4, 7, 9, dan 11.

## Ringkasan Komponen

RePasok menggunakan satu aplikasi web, satu layanan API, satu proses pekerja (worker), dan satu basis data PostgreSQL. Layanan `api` dan `worker` dibangun dari citra Python yang sama dan berbagi modul `app/domain` agar aturan kelayakan hanya ditulis sekali.

```mermaid
flowchart LR
  Web["Next.js (apps/web)"] <-->|"HTTP /api/v1 (Cookie HttpOnly + CSRF)"| API["FastAPI (apps/api)"]
  API <-->|"DATABASE_URL (transaksi pengesahan)"| DB[("PostgreSQL 17")]
  DB <-->|"WORKER_DATABASE_URL (least-privilege)"| Worker["Pekerja Python (app/agent)"]
  Worker <-->|"Eksekusi fungsi manual (7 alat)"| Gemini["Gemini API (GEMINI_MODEL)"]
  Worker <-->|"Fungsi Python murni"| Domain["Mesin Simulasi (app/domain)"]
  API <-->|"Validasi ulang saat commit"| Domain
```

## Prinsip Keamanan & Batas Wewenang

1. **Hanya API pengesahan (`POST /api/v1/proposals/{id}/commit`) yang boleh mengganti alokasi (`orders.slot_id`).**
2. **Pekerja (`worker`)** hanya boleh menyimpan hasil analisis, log peristiwa alat, dan draf usulan (`DRAFT`). Pekerja tidak memiliki izin DB untuk mengubah jadwal pesanan/slot.
3. **Model (Gemini)** tidak menerima akses langsung ke tabel database, kredensial, pesan mentah antar pengguna di luar kode/field tersaring, atau alat untuk menyetujui, menukar alokasi, membayar, maupun mengirim pesan keluar.
4. **Hanya proses `worker`** yang menerima `GEMINI_API_KEY` dan `GEMINI_MODEL`. Layanan `api` dan `web` tidak memegangnya. Pengecualian: di server tanpa proses terus-menerus (`AGENT_ON_DEMAND=true`, [Vercel + Supabase](deploy-vercel.md)) `api` menjalankan agen saat diminta sehingga memegang kunci; agen tetap memakai koneksi database `repasok_worker`.
5. **`api` di server memakai role `repasok_api`** (migrasi `0004_api_role`): hanya baca dan ubah data yang dibutuhkan, tanpa DDL, `TRUNCATE`, atau pembuatan akun. Tes integrasi menjalankan permintaan API dengan role ini. Compose lokal masih memakai pemilik database.
6. **Satu antrean tugas berbasis PostgreSQL (`agent_jobs`).** Belum memakai LangGraph atau OR-Tools pada versi awal karena enumerasi pasangan untuk 2–3 toko masih memadai.

## Peta Layar Web ke Jalur API

| Layar (Draf hlm. 2) | Rute Web | Pihak Utama | Jalur API Terkait |
| --- | --- | --- | --- |
| 1. Kondisi toko | `/kondisi-toko` | Pemilik toko | `GET /api/v1/stocks`, `POST /api/v1/stocks`, `GET /api/v1/orders`, `PATCH /api/v1/orders/{id}` |
| 2. Antrean pasokan | `/antrean` | Distributor | `GET /api/v1/orders`, `GET /api/v1/slots`, `GET /api/v1/stores`, `POST /api/v1/slots`, `POST /api/v1/orders`, `PATCH /api/v1/orders/{id}`, `POST /api/v1/analyses` |
| 3. Analisis agen | `/analisis/[id]` | Distributor | `GET /api/v1/analyses/{id}` (polling tiap 2 detik), `POST /api/v1/analyses/{id}/cancel` |
| 4. Tinjau usulan | `/usulan`, `/usulan/[id]` | Distributor, Toko A/B/C | `GET /api/v1/proposals`, `GET /api/v1/proposals/{id}`, `POST /api/v1/proposals/{id}/publish`, `POST /api/v1/proposals/{id}/decisions` |
| 5. Pengesahan | `/pengesahan/[id]` | Distributor | `GET /api/v1/proposals/{id}`, `POST /api/v1/proposals/{id}/commit` |
| 6. Riwayat | `/riwayat` | Distributor, Toko (terbatas) | `GET /api/v1/proposals`, `GET /api/v1/proposals/{id}/history` |

Halaman masuk (`/login`) dan sesi memakai `POST /api/v1/auth/login`, `GET /api/v1/auth/me`, dan `POST /api/v1/auth/logout`. Isi layar ada di `apps/web/src/screens/`; server tetap menjadi penentu hak akses, bukan menu di web.

## Catatan Penyesuaian Tata Letak Repositori

- Draf hlm. 11 menyebutkan `migrations` dan `tests` di bawah `apps/api`. Struktur ini diikuti sepenuhnya untuk `apps/api/migrations/` dan `apps/api/tests/` (pytest).
- Karena pengujian peramban **Playwright** berbasis Node.js/TypeScript, konfigurasi dan skrip E2E diletakkan di `apps/web/playwright.config.ts` dan `apps/web/e2e/` agar berbagi runtime dan `node_modules` dengan aplikasi web.
- Berkas `infra/postgres/init/00-roles-notes.sql` ditambahkan sebagai catatan pemisahan role PostgreSQL. Role `repasok_worker` diberi hak oleh migrasi `0002_worker_grants` dan login oleh `01-worker-role.sh`.
