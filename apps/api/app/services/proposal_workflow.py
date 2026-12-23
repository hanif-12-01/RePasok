"""Kerangka transaksi pengesahan & perubahan status usulan (Draf hlm. 9).

Urutan pengesahan (`commit_proposal`) yang wajib diimplementasikan:
1. Validasi sesi distributor dan `Idempotency-Key`.
2. Mulai transaksi; `SELECT ... FOR UPDATE` dalam urutan ID konsisten pada kedua pesanan,
   kedua slot, `stock_heads` terkait, proposal, holds, dan decisions.
3. Baca ulang input terkini, persetujuan, penahanan, dan batas waktu. Ulangi simulasi
   lokal tanpa memanggil model. Jika input berbeda, tandai `STALE`, lepas `holds` dalam
   transaksi sah, dan balas `409` tanpa mengubah pesanan.
4. Jika valid: `SET CONSTRAINTS ... DEFERRED` untuk keunikan `orders.slot_id`, tukar dua
   `slot_id`, naikkan revisi, catat keputusan distributor, `audit_events`, status
   `COMMITTED`, respons kunci ulang, lepaskan `holds`, lalu COMMIT.
5. Jangan memanggil layanan eksternal selama baris database terkunci.
"""

from __future__ import annotations


def publish_proposal(proposal_id: str, actor_id: str, idempotency_key: str) -> None:
    raise NotImplementedError("Setup awal: publish usulan & pembuatan holds belum diimplementasikan.")


def record_store_decision(
    proposal_id: str,
    revision: int,
    choice: str,
    actor_id: str,
    idempotency_key: str,
) -> None:
    raise NotImplementedError("Setup awal: pencatatan keputusan toko belum diimplementasikan.")


def commit_proposal(
    proposal_id: str,
    revision: int,
    actor_id: str,
    idempotency_key: str,
) -> None:
    raise NotImplementedError("Setup awal: transaksi atomik pengesahan belum diimplementasikan.")
