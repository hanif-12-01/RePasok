"""Angka pada landing page harus sama persis dengan hasil simulator (data sintetis).

Buat ulang berkasnya: set `UPDATE_LANDING_DATA=1` lalu jalankan tes ini.
"""

from __future__ import annotations

import json
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.domain.simulation import simulate_pair
from app.domain.types import DeliverySlot, OrderRecord, StockState

TARGET = Path(__file__).resolve().parents[3] / "web" / "src" / "lib" / "landing-scenarios.json"
BASE = date(2027, 1, 1)  # hari ke-1; hanya nomor hari yang ditampilkan
NOW = datetime(2027, 1, 1, tzinfo=timezone.utc)
QTY = 20
# toko: (stok, kapasitas, kebutuhan per hari, hari tiba)
STORES = {"A": (12, 30, 4, 6), "B": (30, 40, 2, 2), "C": (28, 40, 2, 2)}


def _side(name: str, demand: int | None = None):
    available, capacity, daily_demand, day = STORES[name]
    eta = BASE + timedelta(days=day - 1)
    order = OrderRecord(
        f"PO-{name}", name, "SKU", QTY, "unit", f"slot-{name}", "ALLOCATED", 1, True, BASE, eta + timedelta(days=5)
    )
    slot = DeliverySlot(f"slot-{name}", "dist", "r", "reg", eta, NOW, 0, 1)
    stock = StockState(name, "SKU", f"snap-{name}", available, capacity, demand or daily_demand, NOW, 1)
    return order, slot, stock


def _schedule(scenarios) -> dict:
    on_time = scenarios[0]
    return {
        "arrivalDay": {
            key: next(d.day_index for d in store.days if d.arrivals)
            for key, store in (("a", on_time.store_a), ("partner", on_time.store_b))
        },
        # Stok akhir tiap hari 1..7 bila tepat waktu.
        "closing": {
            "a": [d.closing_stock for d in on_time.store_a.days],
            "partner": [d.closing_stock for d in on_time.store_b.days],
        },
        "scenarios": [
            {
                "lateA": s.delay_a_days,
                "latePartner": s.delay_b_days,
                "shortageA": s.store_a.total_shortage,
                "shortagePartner": s.store_b.total_shortage,
                "excessA": s.store_a.peak_excess,
                "excessPartner": s.store_b.peak_excess,
                "safe": s.safe,
            }
            for s in scenarios
        ],
    }


def _case(partner: str, partner_demand: int | None = None) -> dict:
    order_a, slot_a, stock_a = _side("A")
    order_b, slot_b, stock_b = _side(partner, partner_demand)
    result = simulate_pair(order_a, slot_a, stock_a, order_b, slot_b, stock_b, BASE, "v0.1-draft", "landing")
    return {
        "partner": partner,
        "partnerDemand": stock_b.daily_demand,
        "partnerCapacity": stock_b.capacity,
        "partnerStock": stock_b.available,
        "swapClass": str(result.swap_class),
        "reasonCode": result.reason_code,
        "baseline": _schedule(result.baseline_scenarios),
        "proposed": _schedule(result.proposed_scenarios),
    }


def build() -> dict:
    return {
        "note": "Data sintetis. Dihasilkan dari app/domain/simulation.py; jangan diubah manual.",
        "qty": QTY,
        "storeA": {"stock": STORES["A"][0], "capacity": STORES["A"][1], "demand": STORES["A"][2]},
        "cases": {
            "ab": _case("B"),
            "ac": _case("C"),
            "abAfterChange": _case("B", partner_demand=5),
        },
    }


def test_landing_numbers_match_the_simulator():
    if not TARGET.parent.is_dir():
        pytest.skip("apps/web tidak tersedia (mis. di dalam citra API).")
    data = build()
    if os.environ.get("UPDATE_LANDING_DATA"):
        TARGET.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    assert json.loads(TARGET.read_text(encoding="utf-8")) == data
    # Klaim pada halaman.
    cases = data["cases"]
    assert [cases[k]["swapClass"] for k in ("ab", "ac", "abAfterChange")] == ["PASS", "PASS", "FRAGILE"]
    assert cases["ab"]["baseline"]["scenarios"][0]["shortageA"] == 12
    assert cases["ab"]["proposed"]["scenarios"][0]["shortageA"] == 0
    assert (cases["ab"]["partnerDemand"], cases["abAfterChange"]["partnerDemand"]) == (2, 5)
    assert cases["ab"]["baseline"]["arrivalDay"] == {"a": 6, "partner": 2}
    # Alasan peringkat pada jejak agen: kelebihan yang dicegah B 6 unit, C 4 unit.
    assert [cases[k]["baseline"]["scenarios"][0]["excessPartner"] for k in ("ab", "ac")] == [6, 4]
