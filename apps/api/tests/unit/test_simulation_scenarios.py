"""Paket uji 192 skenario simulasi stok (Draf Teknis 0.1 hlm. 10).

Membandingkan `app/domain/simulation.py` dengan berkas acuan
`tests/fixtures/TukarGiliran-Uji-Stok.json` (24 kasus, 192 skenario, 384 proyeksi toko).
Hanya memakai stdlib, sehingga bisa dijalankan dengan `unittest` maupun `pytest`.
"""

from __future__ import annotations

import json
import sys
import unittest
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

API_ROOT = Path(__file__).resolve().parents[2]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.domain.simulation import simulate_pair, simulate_store_horizon  # noqa: E402
from app.domain.types import DeliverySlot, OrderRecord, StockState  # noqa: E402

FIXTURE_PATH = API_ROOT / "tests" / "fixtures" / "TukarGiliran-Uji-Stok.json"
FIXTURE = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
PARAMS = FIXTURE["parameters"]
STORES = ("A", "B")
BASE_DATE = date(2026, 12, 23)
MEASURED_AT = datetime(2026, 12, 23, tzinfo=timezone.utc)


def _stock(store: str, demand: int) -> StockState:
    return StockState(
        store_id=store,
        sku="SKU-001",
        snapshot_id=f"snap-{store}",
        available=PARAMS["initial_stock"][store],
        capacity=PARAMS["capacity"][store],
        daily_demand=demand,
        measured_at=MEASURED_AT,
        revision=1,
    )


def _slot(store: str) -> DeliverySlot:
    day = PARAMS["arrival_day_original"][store]
    return DeliverySlot(
        slot_id=f"slot-{store}",
        distributor_id="dist-1",
        route_id="route-1",
        service="REG",
        eta_date=BASE_DATE + timedelta(days=day - 1),
        cutoff_at=MEASURED_AT + timedelta(hours=12),
        cost_idr=50_000,
        revision=1,
    )


def _order(store: str) -> OrderRecord:
    return OrderRecord(
        order_id=f"PO-{store}",
        store_id=store,
        sku="SKU-001",
        qty=PARAMS["order_quantity"][store],
        unit="unit",
        slot_id=f"slot-{store}",
        status="ALLOCATED",
        revision=1,
        opt_in=True,
        earliest=BASE_DATE,
        latest=BASE_DATE + timedelta(days=PARAMS["horizon_days"] - 1),
    )


class ReferenceFixtureTest(unittest.TestCase):
    def test_fixture_is_complete(self) -> None:
        cases = FIXTURE["cases"]
        self.assertEqual(len(cases), 24)
        self.assertEqual(sum(len(case["scenarios"]) for case in cases), 192)
        self.assertEqual(
            Counter(case["swap_class"] for case in cases),
            {"PASS": 9, "FRAGILE": 3, "FAIL": 12},
        )

    def test_192_scenarios_match_reference_numbers(self) -> None:
        for case in FIXTURE["cases"]:
            demand = case["demand_per_day"]
            for scenario in case["scenarios"]:
                arrival = scenario["arrival_day"]
                with self.subTest(case=case["case_id"], plan=scenario["plan"], arrival=arrival):
                    safe = True
                    for store in STORES:
                        metrics = simulate_store_horizon(
                            _stock(store, demand[store]),
                            arrival[store],
                            PARAMS["order_quantity"][store],
                        )
                        safe = safe and metrics.safe
                        self.assertEqual(
                            {
                                "lost": metrics.total_shortage,
                                "excess": metrics.peak_excess,
                                "end": metrics.ending_stock,
                            },
                            scenario["expected"][store],
                        )
                    self.assertEqual(safe, scenario["safe"])

    def test_24_cases_match_reference_class(self) -> None:
        for case in FIXTURE["cases"]:
            demand = case["demand_per_day"]
            with self.subTest(case=case["case_id"]):
                result = simulate_pair(
                    _order("A"), _slot("A"), _stock("A", demand["A"]),
                    _order("B"), _slot("B"), _stock("B", demand["B"]),
                    base_date=BASE_DATE,
                    policy_version="v0.1-draft",
                    input_version="fixture",
                )
                self.assertEqual(result.swap_class.value, case["swap_class"])
                self.assertEqual(
                    result.swap_class.value == "PASS",
                    case["can_propose_if_other_checks_pass"],
                )


if __name__ == "__main__":
    unittest.main()
