"""Data demo harus benar-benar memunculkan skenario Draf Teknis (tanpa database)."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from app.config import get_settings
from app.domain.eligibility import check_pair_eligibility
from app.domain.ranking import rank_candidates
from app.domain.simulation import simulate_pair
from app.domain.types import DeliverySlot, OrderRecord, StockState, SwapClass
from app.seed_demo import DEMO_STORES, demo_order, demo_slot, demo_snapshot, seed_demo_data

TODAY = date(2026, 12, 24)
NOW = datetime(2026, 12, 24, 1, 0, tzinfo=timezone.utc)
ZONE = "Asia/Makassar"


def _records():
    result = {}
    for store in DEMO_STORES:
        slot = demo_slot(store, TODAY, ZONE)
        order = demo_order(store, TODAY)
        snapshot = demo_snapshot(store, NOW)
        result[store.key] = (
            OrderRecord(
                order_id=order.id,
                store_id=order.store_id,
                sku=order.sku,
                qty=order.qty,
                unit=order.unit,
                slot_id=order.slot_id,
                status=order.status,
                revision=order.revision,
                opt_in=order.opt_in,
                earliest=order.earliest,
                latest=order.latest,
            ),
            DeliverySlot(
                slot_id=slot.id,
                distributor_id=slot.distributor_id,
                route_id=slot.route_id,
                service=slot.service,
                eta_date=slot.eta_date,
                cutoff_at=slot.cutoff_at,
                cost_idr=slot.cost_idr,
                revision=slot.revision,
            ),
            StockState(
                store_id=snapshot.store_id,
                sku=snapshot.sku,
                snapshot_id=snapshot.id,
                available=snapshot.available,
                capacity=snapshot.capacity,
                daily_demand=snapshot.daily_demand,
                measured_at=snapshot.measured_at,
                revision=snapshot.revision,
            ),
        )
    return result


def test_five_candidates_and_b_ranks_first():
    records = _records()
    results = {}
    for other in ("b", "c", "d", "e", "f"):
        (order_a, slot_a, stock_a), (order_x, slot_x, stock_x) = records["a"], records[other]
        check = check_pair_eligibility(order_a, slot_a, order_x, slot_x, TODAY, now_utc=NOW)
        assert check.eligible, check.reason_codes
        result = simulate_pair(
            order_a, slot_a, stock_a, order_x, slot_x, stock_x, TODAY, "v0.1-draft", "v1:uji"
        )
        assert result.baseline_scenarios[0].store_a.total_shortage == 12
        results[other] = result

    assert {key: (r.swap_class, r.reason_code) for key, r in results.items()} == {
        "b": (SwapClass.PASS, "SAFE_IMPROVEMENT"),
        "c": (SwapClass.PASS, "SAFE_IMPROVEMENT"),
        "d": (SwapClass.PASS, "SAFE_IMPROVEMENT"),
        "e": (SwapClass.FRAGILE, "SHORTAGE_IF_LATE"),
        "f": (SwapClass.FAIL, "SHORTAGE_ON_NORMAL"),
    }
    assert [results[k].baseline_scenarios[0].store_b.peak_excess for k in "bcd"] == [6, 4, 2]
    ranked = rank_candidates(
        list(results.values()), {o.order_id: s.cutoff_at for o, s, _ in records.values()}
    )
    assert [r.order_b_id for r in ranked] == ["PO-B", "PO-C", "PO-D"]


@pytest.mark.parametrize(
    "env",
    [
        {"APP_ENV": "local", "ALLOW_DEMO_SEED": "false", "DEMO_PASSWORD": "sandi-uji-12345"},
        {"APP_ENV": "production", "ALLOW_DEMO_SEED": "true", "DEMO_PASSWORD": "sandi-uji-12345"},
        {"APP_ENV": "local", "ALLOW_DEMO_SEED": "true", "DEMO_PASSWORD": ""},
    ],
)
def test_seed_is_refused_without_guard(monkeypatch, env):
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    get_settings.cache_clear()
    try:
        with pytest.raises(RuntimeError, match="Seed demo ditolak"):
            seed_demo_data()
    finally:
        get_settings.cache_clear()
