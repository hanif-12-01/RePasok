"""Mesin simulasi deterministik 7 hari — kerangka setup awal.

Konvensi dari Draf Teknis 0.1 hlm. 6 (kiriman masuk SETELAH penjualan harian):
    terpenuhi              = min(stok_awal_hari, kebutuhan)
    kurang                 = kebutuhan - terpenuhi
    stok_akhir             = stok_awal_hari - terpenuhi + kiriman_hari_ini
    lebih                  = max(0, stok_akhir - kapasitas)
    stok_awal_hari_berikut = stok_akhir

Catatan:
- Uji 4 variasi keterlambatan per jadwal (awal dan usulan): (0, 0), (1, 0), (0, 1), (1, 1).
- Kelas hasil: FAIL, FRAGILE, PASS (PASS hanya jika ada risiko nyata pada minimal satu
  skenario jadwal awal dan seluruh 4 skenario jadwal usulan aman).
- Validasi angka nantinya wajib memakai berkas pendamping `TukarGiliran-Uji-Stok.json`
  (192 skenario / 384 proyeksi toko) yang saat ini belum tersedia di repositori.
"""

from __future__ import annotations

from datetime import date

from app.domain.types import (
    DeliverySlot,
    OrderRecord,
    PairSimulationResult,
    StockState,
    StoreScenarioMetrics,
)


DELAY_VARIATIONS: tuple[tuple[int, int], ...] = (
    (0, 0),
    (1, 0),
    (0, 1),
    (1, 1),
)
HORIZON_DAYS = 7


def simulate_store_horizon(
    stock: StockState,
    delivery_day_index: int,
    qty: int,
    horizon_days: int = HORIZON_DAYS,
) -> StoreScenarioMetrics:
    """Stub: jalankan simulasi harian satu toko selama `horizon_days` hari."""
    raise NotImplementedError(
        "Setup awal: perhitungan iterasi harian 7 hari belum diimplementasikan."
    )


def simulate_pair(
    order_a: OrderRecord,
    slot_a: DeliverySlot,
    stock_a: StockState,
    order_b: OrderRecord,
    slot_b: DeliverySlot,
    stock_b: StockState,
    base_date: date,
    policy_version: str,
    input_version: str,
) -> PairSimulationResult:
    """Stub: uji jadwal awal dan usulan pada 4 variasi keterlambatan."""
    raise NotImplementedError(
        "Setup awal: evaluasi pasangan dan klasifikasi PASS/FRAGILE/FAIL belum diimplementasikan."
    )
