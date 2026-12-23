"""Penyaringan kandidat pasangan sebelum simulasi — kerangka setup awal.

Aturan dari Draf Teknis 0.1 hlm. 6 (TODO implementasi & validasi asumsi bisnis):
- Cocokkan distributor, SKU, satuan, jumlah (`qty`), layanan, biaya (`cost_idr`), dan koridor (`route_id`).
- Tanggal tiba (`eta_date`) berbeda.
- Kedua pesanan belum berlabel, belum dimuat, dan masih dapat diubah (`opt_in` & aturan kunci pesanan).
- Rentang penerimaan kedua toko mencakup seluruh tanggal usulan termasuk skenario keterlambatan +1 hari.
- Semua tanggal (termasuk terlambat) harus berada dalam horizon 7 hari.
- Satu kiriman per toko untuk SKU ini.
- Konfirmasi asumsi utama: bolehkah pesanan yang sudah dibayar bertukar sebelum label dibuat?
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from app.domain.types import DeliverySlot, OrderRecord


HORIZON_DAYS = 7


@dataclass(frozen=True)
class EligibilityCheckResult:
    eligible: bool
    reason_codes: tuple[str, ...]


def check_pair_eligibility(
    order_a: OrderRecord,
    slot_a: DeliverySlot,
    order_b: OrderRecord,
    slot_b: DeliverySlot,
    base_date: date,
) -> EligibilityCheckResult:
    """Stub: periksa apakah dua pesanan memenuhi seluruh syarat operasional."""
    raise NotImplementedError(
        "Setup awal: aturan saring pasangan belum diimplementasikan "
        "(validasi terlebih dahulu aturan kunci pesanan pasca-pembayaran & konversi satuan)."
    )
