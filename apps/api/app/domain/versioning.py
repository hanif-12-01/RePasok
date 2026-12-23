"""Aturan kesegaran data, versi input, dan batas waktu usulan — kerangka setup awal.

Draf Teknis 0.1 hlm. 7 & 9:
- Usia data stok maks. 24 jam (TODO: konfirmasi ulang batas 24 jam sebagai usulan tambahan).
- Waktu pengukuran (`measured_at`) tidak boleh di masa depan.
- Kapasitas harus diketahui (> 0); konversi satuan harus sudah disetujui.
- `input_version` memuat: ID kedua pesanan, revisi pesanan & slot, 2 ID snapshot stok,
  tanggal dasar lokal (mis. Asia/Makassar), dan `policy_version`.
- `expires_at` = min(cutoff_A, cutoff_B, expiry_data, pergantian_tanggal_lokal, published_at + 30m).
"""

from __future__ import annotations

from datetime import date, datetime


MAX_STOCK_AGE_HOURS = 24
PROPOSAL_TTL_MINUTES = 30


def validate_stock_freshness(measured_at: datetime, now_utc: datetime) -> None:
    """Stub: validasi bahwa stok tidak di masa depan dan berumur <= 24 jam."""
    raise NotImplementedError(
        "Setup awal: validasi kesegaran stok belum diimplementasikan."
    )


def compute_input_version(
    order_a_id: str,
    order_a_revision: int,
    slot_a_revision: int,
    snapshot_a_id: str,
    order_b_id: str,
    order_b_revision: int,
    slot_b_revision: int,
    snapshot_b_id: str,
    local_base_date: date,
    policy_version: str,
) -> str:
    """Stub: bangun pengenal versi input deterministik untuk deteksi data usang (`STALE`)."""
    raise NotImplementedError(
        "Setup awal: pembentuk hash/string input_version belum diimplementasikan."
    )


def compute_proposal_expires_at(
    cutoff_a: datetime,
    cutoff_b: datetime,
    stock_a_measured_at: datetime,
    stock_b_measured_at: datetime,
    published_at: datetime,
    timezone_name: str,
) -> datetime:
    """Stub: hitung waktu kedaluwarsa terawal dari lima batas pada Draf hlm. 9."""
    raise NotImplementedError(
        "Setup awal: perhitungan expires_at usulan belum diimplementasikan."
    )
