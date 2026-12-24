"""Mesin simulasi deterministik 7 hari — RePasok (sebelumnya TukarGiliran).

Konvensi dari Draf Teknis 0.1 hlm. 6 (kiriman masuk SETELAH penjualan harian):
    terpenuhi              = min(stok_awal_hari, kebutuhan)
    kurang                 = kebutuhan - terpenuhi
    stok_akhir             = stok_awal_hari - terpenuhi + kiriman_hari_ini
    lebih                  = max(0, stok_akhir - kapasitas)
    stok_awal_hari_berikut = stok_akhir

Catatan implementasi:
- Konvensi indeks hari: `base_date` dianggap hari ke-1 (`day_index = (eta_date - base_date).days + 1`).
  Asumsi pemetaan tanggal kalender ke hari ke-1..7 ini perlu dicocokkan ulang saat
  berkas resmi `TukarGiliran-Uji-Stok.json` tersedia.
- Uji 4 variasi keterlambatan per jadwal (awal dan usulan): (0, 0), (1, 0), (0, 1), (1, 1).
- Semua tanggal kedatangan (termasuk +1 hari terlambat) wajib berada dalam rentang `1..horizon_days`.
- Kelas hasil:
  - `FAIL`: jadwal usulan normal saja sudah gagal, atau tidak ada risiko pada seluruh skenario awal.
  - `FRAGILE`: jadwal usulan normal aman, tetapi minimal satu skenario terlambat gagal.
  - `PASS`: keempat skenario usulan aman DAN minimal satu skenario awal berisiko.
- Validasi angka penuh terhadap 192 skenario / 384 proyeksi toko menunggu berkas pendamping
  `TukarGiliran-Uji-Stok.json` yang saat ini belum tersedia di repositori.
"""

from __future__ import annotations

from datetime import date

from app.domain.types import (
    DailyProjection,
    DelayScenarioResult,
    DeliverySlot,
    OrderRecord,
    PairSimulationResult,
    StockState,
    StoreScenarioMetrics,
    SwapClass,
)


DELAY_VARIATIONS: tuple[tuple[int, int], ...] = (
    (0, 0),
    (1, 0),
    (0, 1),
    (1, 1),
)
HORIZON_DAYS = 7


def eta_date_to_day_index(eta_date: date, base_date: date) -> int:
    """Konversi tanggal tiba menjadi indeks hari 1-based dengan `base_date` sebagai hari ke-1."""
    return (eta_date - base_date).days + 1


def simulate_store_horizon(
    stock: StockState,
    delivery_day_index: int,
    qty: int,
    horizon_days: int = HORIZON_DAYS,
) -> StoreScenarioMetrics:
    """Jalankan simulasi harian satu toko selama `horizon_days` hari.

    Stok akhir tidak dipangkas pada batas kapasitas agar puncak kelebihan
    (`peak_excess`) tetap akurat sesuai Draf Teknis 0.1 hlm. 6.
    """
    if stock.available < 0:
        raise ValueError("Stok tersedia tidak boleh negatif.")
    if stock.daily_demand < 0:
        raise ValueError("Kebutuhan harian tidak boleh negatif.")
    if stock.capacity <= 0:
        raise ValueError("Kapasitas penyimpanan harus positif.")
    if qty <= 0:
        raise ValueError("Jumlah pesanan harus positif.")
    if horizon_days <= 0:
        raise ValueError("Horizon simulasi harus positif.")
    if not (1 <= delivery_day_index <= horizon_days):
        raise ValueError(
            f"Hari kedatangan ({delivery_day_index}) harus berada di rentang 1..{horizon_days}."
        )

    opening_stock = stock.available
    total_shortage = 0
    peak_excess = 0
    days: list[DailyProjection] = []

    for day_index in range(1, horizon_days + 1):
        demand = stock.daily_demand
        fulfilled = min(opening_stock, demand)
        shortage = demand - fulfilled
        arrivals = qty if day_index == delivery_day_index else 0
        closing_stock = opening_stock - fulfilled + arrivals
        excess = max(0, closing_stock - stock.capacity)

        total_shortage += shortage
        if excess > peak_excess:
            peak_excess = excess

        days.append(
            DailyProjection(
                day_index=day_index,
                opening_stock=opening_stock,
                demand=demand,
                fulfilled=fulfilled,
                shortage=shortage,
                arrivals=arrivals,
                closing_stock=closing_stock,
                excess_over_capacity=excess,
            )
        )
        opening_stock = closing_stock

    return StoreScenarioMetrics(
        store_id=stock.store_id,
        total_shortage=total_shortage,
        peak_excess=peak_excess,
        ending_stock=opening_stock,
        safe=(total_shortage == 0 and peak_excess == 0),
        days=tuple(days),
    )


def _failure_reason(scenarios: tuple[DelayScenarioResult, ...], suffix: str) -> str:
    has_shortage = any(
        sc.store_a.total_shortage > 0 or sc.store_b.total_shortage > 0 for sc in scenarios
    )
    has_excess = any(
        sc.store_a.peak_excess > 0 or sc.store_b.peak_excess > 0 for sc in scenarios
    )
    if has_shortage and has_excess:
        return f"SHORTAGE_AND_EXCESS_{suffix}"
    if has_shortage:
        return f"SHORTAGE_{suffix}"
    return f"EXCESS_{suffix}"


def _run_schedule(
    order_a: OrderRecord,
    stock_a: StockState,
    base_day_a: int,
    order_b: OrderRecord,
    stock_b: StockState,
    base_day_b: int,
    horizon_days: int = HORIZON_DAYS,
) -> tuple[DelayScenarioResult, ...]:
    results: list[DelayScenarioResult] = []
    for delay_a, delay_b in DELAY_VARIATIONS:
        day_a = base_day_a + delay_a
        day_b = base_day_b + delay_b
        metrics_a = simulate_store_horizon(stock_a, day_a, order_a.qty, horizon_days)
        metrics_b = simulate_store_horizon(stock_b, day_b, order_b.qty, horizon_days)
        results.append(
            DelayScenarioResult(
                delay_a_days=delay_a,
                delay_b_days=delay_b,
                store_a=metrics_a,
                store_b=metrics_b,
                safe=(metrics_a.safe and metrics_b.safe),
            )
        )
    return tuple(results)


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
    """Uji jadwal awal dan jadwal usulan (tukar slot A dan B) pada 4 variasi keterlambatan."""
    day_a = eta_date_to_day_index(slot_a.eta_date, base_date)
    day_b = eta_date_to_day_index(slot_b.eta_date, base_date)

    # Semua skenario termasuk keterlambatan +1 hari wajib masuk horizon 7 hari.
    max_delay = max(max(da, db) for da, db in DELAY_VARIATIONS)
    for label, day_idx in (("slot_a", day_a), ("slot_b", day_b)):
        if day_idx < 1 or day_idx + max_delay > HORIZON_DAYS:
            raise ValueError(
                f"Tanggal {label} (hari {day_idx}, terlambat +{max_delay}) berada di luar "
                f"horizon 1..{HORIZON_DAYS}."
            )

    # Jadwal awal: A di slot_a, B di slot_b.
    baseline_scenarios = _run_schedule(
        order_a=order_a,
        stock_a=stock_a,
        base_day_a=day_a,
        order_b=order_b,
        stock_b=stock_b,
        base_day_b=day_b,
    )
    # Jadwal usulan: A pindah ke slot_b, B pindah ke slot_a.
    proposed_scenarios = _run_schedule(
        order_a=order_a,
        stock_a=stock_a,
        base_day_a=day_b,
        order_b=order_b,
        stock_b=stock_b,
        base_day_b=day_a,
    )

    normal_proposed = proposed_scenarios[0]
    late_proposed = proposed_scenarios[1:]
    has_baseline_risk = any(not sc.safe for sc in baseline_scenarios)

    if not normal_proposed.safe:
        swap_class = SwapClass.FAIL
        reason_code = _failure_reason((normal_proposed,), "ON_NORMAL")
    elif any(not sc.safe for sc in late_proposed):
        swap_class = SwapClass.FRAGILE
        reason_code = _failure_reason(late_proposed, "IF_LATE")
    elif not has_baseline_risk:
        swap_class = SwapClass.FAIL
        reason_code = "NO_BASELINE_RISK"
    else:
        swap_class = SwapClass.PASS
        reason_code = "SAFE_IMPROVEMENT"

    return PairSimulationResult(
        policy_version=policy_version,
        input_version=input_version,
        order_a_id=order_a.order_id,
        order_b_id=order_b.order_id,
        swap_class=swap_class,
        reason_code=reason_code,
        baseline_scenarios=baseline_scenarios,
        proposed_scenarios=proposed_scenarios,
    )
