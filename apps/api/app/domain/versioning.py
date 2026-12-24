"""Aturan kesegaran data, versi input, dan batas waktu usulan — RePasok.

Draf Teknis 0.1 hlm. 7 & 9:
- Usia data stok maks. 24 jam (catatan: batas 24 jam adalah usulan tambahan yang
  tetap perlu divalidasi tim sebelum produksi).
- Waktu pengukuran (`measured_at`) tidak boleh di masa depan.
- `input_version` memuat: ID kedua pesanan, revisi pesanan & slot, 2 ID snapshot stok,
  tanggal dasar lokal (mis. Asia/Makassar), dan `policy_version`.
- `expires_at` = min(cutoff_A, cutoff_B, expiry_data, pergantian_tanggal_lokal, published_at + 30m).
- Catatan runtime: verifikasi `ZoneInfo("Asia/Makassar")` di dalam image Docker `python:3.12-slim`
  saat tahap instalasi dilakukan (paket `tzdata` mungkin diperlukan pada container minimal).
"""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo


MAX_STOCK_AGE_HOURS = 24
PROPOSAL_TTL_MINUTES = 30


class StockFreshnessError(ValueError):
    """Dilempar jika `measured_at` berada di masa depan atau lebih tua dari 24 jam."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _require_utc(dt: datetime, label: str) -> datetime:
    if dt.tzinfo is None:
        raise ValueError(f"{label} wajib timezone-aware.")
    return dt.astimezone(timezone.utc)


def validate_stock_freshness(measured_at: datetime, now_utc: datetime) -> None:
    """Validasi bahwa stok tidak di masa depan dan berumur <= `MAX_STOCK_AGE_HOURS`."""
    measured = _require_utc(measured_at, "measured_at")
    now = _require_utc(now_utc, "now_utc")
    if measured > now:
        raise StockFreshnessError(
            "MEASURED_AT_IN_FUTURE",
            "Waktu pengukuran stok tidak boleh berada di masa depan.",
        )
    if (now - measured) > timedelta(hours=MAX_STOCK_AGE_HOURS):
        raise StockFreshnessError(
            "STOCK_DATA_STALE",
            f"Data stok berumur lebih dari {MAX_STOCK_AGE_HOURS} jam dan wajib diperbarui.",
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
    """Bangun pengenal versi input kanonis (tidak bergantung urutan argumen A/B)."""
    pair_entries = sorted(
        [
            {
                "order_id": order_a_id,
                "order_revision": order_a_revision,
                "slot_revision": slot_a_revision,
                "snapshot_id": snapshot_a_id,
            },
            {
                "order_id": order_b_id,
                "order_revision": order_b_revision,
                "slot_revision": slot_b_revision,
                "snapshot_id": snapshot_b_id,
            },
        ],
        key=lambda entry: entry["order_id"],
    )
    payload = {
        "local_base_date": local_base_date.isoformat(),
        "policy_version": policy_version,
        "orders": pair_entries,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return f"v1:{digest}"


def compute_proposal_expires_at(
    cutoff_a: datetime,
    cutoff_b: datetime,
    stock_a_measured_at: datetime,
    stock_b_measured_at: datetime,
    published_at: datetime,
    timezone_name: str,
) -> datetime:
    """Hitung waktu kedaluwarsa terawal (UTC) dari lima batas pada Draf hlm. 9."""
    c_a = _require_utc(cutoff_a, "cutoff_a")
    c_b = _require_utc(cutoff_b, "cutoff_b")
    m_a = _require_utc(stock_a_measured_at, "stock_a_measured_at")
    m_b = _require_utc(stock_b_measured_at, "stock_b_measured_at")
    pub = _require_utc(published_at, "published_at")

    data_expiry = min(m_a, m_b) + timedelta(hours=MAX_STOCK_AGE_HOURS)
    ttl_expiry = pub + timedelta(minutes=PROPOSAL_TTL_MINUTES)

    tz = ZoneInfo(timezone_name)
    local_pub = pub.astimezone(tz)
    next_local_date = local_pub.date() + timedelta(days=1)
    next_midnight_utc = datetime.combine(next_local_date, time.min, tzinfo=tz).astimezone(
        timezone.utc
    )

    return min(c_a, c_b, data_expiry, next_midnight_utc, ttl_expiry)
