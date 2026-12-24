"""Pengurutan kandidat pasangan lolos (`PASS`) — RePasok (sebelumnya TukarGiliran).

Urutan aturan dari Draf Teknis 0.1 hlm. 6:
1. Penurunan total kekurangan pada jadwal normal (paling besar diutamakan).
2. Penurunan jumlah puncak kelebihan kapasitas tiap toko (paling besar diutamakan).
3. Batas perubahan (`cutoff_at`) paling awal.
4. ID pesanan terkecil (tie-breaker deterministik).
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timezone

from app.domain.types import DelayScenarioResult, PairSimulationResult, SwapClass


def _normal_scenario(scenarios: tuple[DelayScenarioResult, ...], label: str) -> DelayScenarioResult:
    for scenario in scenarios:
        if scenario.delay_a_days == 0 and scenario.delay_b_days == 0:
            return scenario
    raise ValueError(f"Skenario normal (0, 0) tidak ditemukan pada {label}.")


def _to_utc(dt: datetime, label: str) -> datetime:
    if dt.tzinfo is None:
        raise ValueError(f"cutoff_at untuk '{label}' wajib timezone-aware.")
    return dt.astimezone(timezone.utc)


def rank_candidates(
    results: Sequence[PairSimulationResult],
    cutoff_by_order: dict[str, datetime],
) -> list[PairSimulationResult]:
    """Kembalikan daftar kandidat `PASS` terurut deterministik."""
    passing = [item for item in results if item.swap_class == SwapClass.PASS]

    def sort_key(item: PairSimulationResult) -> tuple[int, int, datetime, str, str]:
        if item.order_a_id not in cutoff_by_order or item.order_b_id not in cutoff_by_order:
            raise KeyError(
                f"cutoff_at tidak lengkap untuk pasangan ({item.order_a_id}, {item.order_b_id})."
            )

        base_norm = _normal_scenario(item.baseline_scenarios, "baseline_scenarios")
        prop_norm = _normal_scenario(item.proposed_scenarios, "proposed_scenarios")

        base_shortage = base_norm.store_a.total_shortage + base_norm.store_b.total_shortage
        prop_shortage = prop_norm.store_a.total_shortage + prop_norm.store_b.total_shortage
        shortage_reduction = base_shortage - prop_shortage

        base_excess = base_norm.store_a.peak_excess + base_norm.store_b.peak_excess
        prop_excess = prop_norm.store_a.peak_excess + prop_norm.store_b.peak_excess
        excess_reduction = base_excess - prop_excess

        earliest_cutoff = min(
            _to_utc(cutoff_by_order[item.order_a_id], item.order_a_id),
            _to_utc(cutoff_by_order[item.order_b_id], item.order_b_id),
        )
        small_id, large_id = sorted((item.order_a_id, item.order_b_id))
        return (-shortage_reduction, -excess_reduction, earliest_cutoff, small_id, large_id)

    return sorted(passing, key=sort_key)
