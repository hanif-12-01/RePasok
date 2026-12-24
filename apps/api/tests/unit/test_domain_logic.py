"""Unit test domain murni RePasok berbasis Python stdlib (`unittest`).

Menguji contoh sintetis eksplisit pada TukarGiliran / Draf Teknis 0.1 (hlm. 1, 5, 6, 7, 9, 10).
CATATAN: Berkas resmi 192 skenario `TukarGiliran-Uji-Stok.json` belum tersedia;
pengujian penuh 192 skenario tetap berada di `test_simulation_scenarios.py` (skip).

Jalankan tanpa memasang dependensi eksternal:
    python -B -m unittest discover -s apps/api/tests/unit -p "test_*.py" -v
"""

from __future__ import annotations

import sys
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

API_ROOT = Path(__file__).resolve().parents[2]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.domain.eligibility import check_pair_eligibility
from app.domain.ranking import rank_candidates
from app.domain.simulation import simulate_pair, simulate_store_horizon
from app.domain.types import DeliverySlot, OrderRecord, StockState, SwapClass
from app.domain.versioning import (
    StockFreshnessError,
    compute_input_version,
    compute_proposal_expires_at,
    validate_stock_freshness,
)


BASE_DATE = date(2026, 12, 23)
NOW_UTC = datetime(2026, 12, 23, 2, 0, tzinfo=timezone.utc)


def _make_stock(
    store_id: str,
    available: int,
    capacity: int,
    daily_demand: int,
    measured_at: datetime | None = None,
) -> StockState:
    return StockState(
        store_id=store_id,
        sku="SKU-001",
        snapshot_id=f"snap-{store_id}",
        available=available,
        capacity=capacity,
        daily_demand=daily_demand,
        measured_at=measured_at or NOW_UTC,
        revision=1,
    )


def _make_slot(
    slot_id: str,
    eta_day_index: int,
    *,
    distributor_id: str = "dist-1",
    route_id: str = "route-kpg-1",
    service: str = "REG",
    cost_idr: int = 50000,
    cutoff_hours_ahead: int = 12,
) -> DeliverySlot:
    return DeliverySlot(
        slot_id=slot_id,
        distributor_id=distributor_id,
        route_id=route_id,
        service=service,
        eta_date=BASE_DATE + timedelta(days=eta_day_index - 1),
        cutoff_at=NOW_UTC + timedelta(hours=cutoff_hours_ahead),
        cost_idr=cost_idr,
        revision=1,
    )


def _make_order(
    order_id: str,
    store_id: str,
    slot_id: str,
    *,
    sku: str = "SKU-001",
    qty: int = 20,
    unit: str = "dus",
    status: str = "ALLOCATED",
    opt_in: bool = True,
    earliest_day: int = 1,
    latest_day: int = 7,
) -> OrderRecord:
    return OrderRecord(
        order_id=order_id,
        store_id=store_id,
        sku=sku,
        qty=qty,
        unit=unit,
        slot_id=slot_id,
        status=status,
        revision=1,
        opt_in=opt_in,
        earliest=BASE_DATE + timedelta(days=earliest_day - 1),
        latest=BASE_DATE + timedelta(days=latest_day - 1),
    )


class SimulationLogicTest(unittest.TestCase):
    def test_case_a4_b2_pass_matches_draft_numbers(self) -> None:
        # Draf Teknis 0.1 hlm. 1 & 10: A(12/30, 4/hari, hari 6), B(30/40, 2/hari, hari 2)
        stock_a = _make_stock("A", 12, 30, 4)
        stock_b = _make_stock("B", 30, 40, 2)
        slot_a = _make_slot("S-6", 6)
        slot_b = _make_slot("S-2", 2)
        order_a = _make_order("PO-A", "A", "S-6")
        order_b = _make_order("PO-B", "B", "S-2")

        res = simulate_pair(
            order_a, slot_a, stock_a,
            order_b, slot_b, stock_b,
            base_date=BASE_DATE,
            policy_version="v0.1-draft",
            input_version="iv-1",
        )
        self.assertEqual(res.swap_class, SwapClass.PASS)
        self.assertEqual(res.reason_code, "SAFE_IMPROVEMENT")

        base_norm = res.baseline_scenarios[0]
        self.assertEqual(base_norm.store_a.total_shortage, 12)
        self.assertEqual(base_norm.store_b.peak_excess, 6)
        self.assertEqual(base_norm.store_b.days[1].closing_stock, 46)

        prop_norm = res.proposed_scenarios[0]
        self.assertTrue(prop_norm.safe)
        self.assertEqual(prop_norm.store_a.days[1].closing_stock, 24)
        self.assertEqual(prop_norm.store_a.ending_stock, 4)
        self.assertEqual(prop_norm.store_b.days[5].closing_stock, 38)
        self.assertEqual(prop_norm.store_b.ending_stock, 36)

    def test_case_a4_b5_is_fragile_shortage_if_late(self) -> None:
        # Draf Teknis 0.1 hlm. 5 & 10: B butuh 5/hari -> hari 6 aman, hari 7 kurang 5
        stock_a = _make_stock("A", 12, 30, 4)
        stock_b = _make_stock("B", 30, 40, 5)
        slot_a = _make_slot("S-6", 6)
        slot_b = _make_slot("S-2", 2)
        order_a = _make_order("PO-A", "A", "S-6")
        order_b = _make_order("PO-B", "B", "S-2")

        res = simulate_pair(
            order_a, slot_a, stock_a,
            order_b, slot_b, stock_b,
            base_date=BASE_DATE,
            policy_version="v0.1-draft",
            input_version="iv-2",
        )
        self.assertEqual(res.swap_class, SwapClass.FRAGILE)
        self.assertEqual(res.reason_code, "SHORTAGE_IF_LATE")
        self.assertTrue(res.proposed_scenarios[0].safe)
        # Skenario (delay_a=0, delay_b=1) -> jadwal usulan (2, 7), B tiba hari ke-7
        late_b_scenario = next(
            s for s in res.proposed_scenarios if s.delay_a_days == 0 and s.delay_b_days == 1
        )
        self.assertEqual(late_b_scenario.store_b.total_shortage, 5)

    def test_case_a4_b1_is_fail_due_to_excess(self) -> None:
        # Draf Teknis 0.1 hlm. 10: B butuh 1/hari -> hari 6 simpan 44 (lebih 4)
        stock_a = _make_stock("A", 12, 30, 4)
        stock_b = _make_stock("B", 30, 40, 1)
        slot_a = _make_slot("S-6", 6)
        slot_b = _make_slot("S-2", 2)
        order_a = _make_order("PO-A", "A", "S-6")
        order_b = _make_order("PO-B", "B", "S-2")

        res = simulate_pair(
            order_a, slot_a, stock_a,
            order_b, slot_b, stock_b,
            base_date=BASE_DATE,
            policy_version="v0.1-draft",
            input_version="iv-3",
        )
        self.assertEqual(res.swap_class, SwapClass.FAIL)
        self.assertEqual(res.reason_code, "EXCESS_ON_NORMAL")
        self.assertEqual(res.proposed_scenarios[0].store_b.days[5].closing_stock, 44)
        self.assertEqual(res.proposed_scenarios[0].store_b.peak_excess, 4)

    def test_store_c_scenario_matches_draft_page_5(self) -> None:
        # Draf Teknis 0.1 hlm. 5: C punya 28, butuh 2/hari, kap 40 -> hari ke-6 stok 36
        stock_c = _make_stock("C", 28, 40, 2)
        metrics_c = simulate_store_horizon(stock_c, delivery_day_index=6, qty=20)
        self.assertTrue(metrics_c.safe)
        self.assertEqual(metrics_c.days[5].closing_stock, 36)

    def test_no_baseline_risk_is_rejected_as_fail(self) -> None:
        stock_a = _make_stock("A", 20, 60, 2)
        stock_b = _make_stock("B", 20, 60, 2)
        slot_a = _make_slot("S-3", 3)
        slot_b = _make_slot("S-5", 5)
        res = simulate_pair(
            _make_order("PO-A", "A", "S-3"),
            slot_a,
            stock_a,
            _make_order("PO-B", "B", "S-5"),
            slot_b,
            stock_b,
            base_date=BASE_DATE,
            policy_version="v0.1-draft",
            input_version="iv-4",
        )
        self.assertEqual(res.swap_class, SwapClass.FAIL)
        self.assertEqual(res.reason_code, "NO_BASELINE_RISK")

    def test_out_of_horizon_delay_raises_value_error(self) -> None:
        stock_a = _make_stock("A", 12, 30, 4)
        stock_b = _make_stock("B", 30, 40, 2)
        with self.assertRaises(ValueError):
            simulate_pair(
                _make_order("PO-A", "A", "S-7"),
                _make_slot("S-7", 7),  # 7 + 1 = 8 > horizon 7
                stock_a,
                _make_order("PO-B", "B", "S-2"),
                _make_slot("S-2", 2),
                stock_b,
                base_date=BASE_DATE,
                policy_version="v0.1-draft",
                input_version="iv-5",
            )


class EligibilityAndRankingTest(unittest.TestCase):
    def test_valid_pair_is_eligible(self) -> None:
        slot_a = _make_slot("S-6", 6)
        slot_b = _make_slot("S-2", 2)
        res = check_pair_eligibility(
            _make_order("PO-A", "A", "S-6"),
            slot_a,
            _make_order("PO-B", "B", "S-2"),
            slot_b,
            BASE_DATE,
            now_utc=NOW_UTC,
        )
        self.assertTrue(res.eligible)
        self.assertEqual(res.reason_codes, ())

    def test_mismatch_and_locked_orders_are_rejected(self) -> None:
        res = check_pair_eligibility(
            _make_order("PO-A", "A", "S-6", sku="SKU-A", unit="pcs", qty=10, opt_in=False, status="LABELED"),
            _make_slot("S-6", 6, route_id="R1", service="EXP", cost_idr=90000),
            _make_order("PO-B", "B", "S-6", sku="SKU-B", unit="dus", qty=20, opt_in=True, status="ALLOCATED"),
            _make_slot("S-6", 6, distributor_id="dist-2", route_id="R2", service="REG", cost_idr=50000),
            BASE_DATE,
        )
        self.assertFalse(res.eligible)
        for code in (
            "DISTRIBUTOR_MISMATCH",
            "SKU_MISMATCH",
            "UNIT_MISMATCH",
            "QTY_MISMATCH",
            "SERVICE_MISMATCH",
            "COST_MISMATCH",
            "ROUTE_MISMATCH",
            "SAME_ETA_DATE",
            "STORE_NOT_OPTED_IN",
            "ORDER_LOCKED_OR_LABELED",
        ):
            self.assertIn(code, res.reason_codes)

    def test_paid_order_blocked_conservatively_until_policy_enabled(self) -> None:
        slot_a = _make_slot("S-6", 6)
        slot_b = _make_slot("S-2", 2)
        blocked = check_pair_eligibility(
            _make_order("PO-A", "A", "S-6", status="PAID"),
            slot_a,
            _make_order("PO-B", "B", "S-2", status="ALLOCATED"),
            slot_b,
            BASE_DATE,
        )
        self.assertFalse(blocked.eligible)
        self.assertIn("PAID_ORDER_NEEDS_POLICY", blocked.reason_codes)

        allowed = check_pair_eligibility(
            _make_order("PO-A", "A", "S-6", status="PAID"),
            slot_a,
            _make_order("PO-B", "B", "S-2", status="ALLOCATED"),
            slot_b,
            BASE_DATE,
            allow_paid_pre_label=True,
        )
        self.assertTrue(allowed.eligible)

    def test_ranking_prefers_ab_over_ac_on_excess_prevented_and_skips_non_pass(self) -> None:
        stock_a = _make_stock("A", 12, 30, 4)
        stock_b = _make_stock("B", 30, 40, 2)
        stock_c = _make_stock("C", 28, 40, 2)
        stock_fail = _make_stock("D", 30, 40, 1)

        slot_a = _make_slot("S-6", 6)
        slot_b = _make_slot("S-2B", 2)
        slot_c = _make_slot("S-2C", 2)
        slot_d = _make_slot("S-2D", 2)

        res_ab = simulate_pair(
            _make_order("PO-A", "A", "S-6"), slot_a, stock_a,
            _make_order("PO-B", "B", "S-2B"), slot_b, stock_b,
            BASE_DATE, "v0.1-draft", "iv-ab",
        )
        res_ac = simulate_pair(
            _make_order("PO-A", "A", "S-6"), slot_a, stock_a,
            _make_order("PO-C", "C", "S-2C"), slot_c, stock_c,
            BASE_DATE, "v0.1-draft", "iv-ac",
        )
        res_ad_fail = simulate_pair(
            _make_order("PO-A", "A", "S-6"), slot_a, stock_a,
            _make_order("PO-D", "D", "S-2D"), slot_d, stock_fail,
            BASE_DATE, "v0.1-draft", "iv-ad",
        )

        cutoffs = {
            "PO-A": NOW_UTC + timedelta(hours=10),
            "PO-B": NOW_UTC + timedelta(hours=10),
            "PO-C": NOW_UTC + timedelta(hours=10),
            "PO-D": NOW_UTC + timedelta(hours=10),
        }
        ranked = rank_candidates([res_ac, res_ad_fail, res_ab], cutoffs)
        self.assertEqual([(r.order_a_id, r.order_b_id) for r in ranked], [("PO-A", "PO-B"), ("PO-A", "PO-C")])


class VersioningAndExpiryTest(unittest.TestCase):
    def test_freshness_rejects_future_and_stale_data(self) -> None:
        validate_stock_freshness(NOW_UTC - timedelta(hours=24), NOW_UTC)
        with self.assertRaises(StockFreshnessError) as fut:
            validate_stock_freshness(NOW_UTC + timedelta(seconds=1), NOW_UTC)
        self.assertEqual(fut.exception.code, "MEASURED_AT_IN_FUTURE")

        with self.assertRaises(StockFreshnessError) as stale:
            validate_stock_freshness(NOW_UTC - timedelta(hours=24, seconds=1), NOW_UTC)
        self.assertEqual(stale.exception.code, "STOCK_DATA_STALE")

    def test_input_version_is_order_independent_and_change_sensitive(self) -> None:
        v1 = compute_input_version("PO-A", 1, 1, "sA", "PO-B", 2, 1, "sB", BASE_DATE, "v0.1")
        v2 = compute_input_version("PO-B", 2, 1, "sB", "PO-A", 1, 1, "sA", BASE_DATE, "v0.1")
        v3 = compute_input_version("PO-A", 1, 1, "sA", "PO-B", 3, 1, "sB", BASE_DATE, "v0.1")
        self.assertEqual(v1, v2)
        self.assertNotEqual(v1, v3)

    def test_proposal_expires_at_picks_earliest_of_five_bounds(self) -> None:
        # 2026-12-23 15:50 UTC = 2026-12-23 23:50 Asia/Makassar (UTC+8)
        published_late = datetime(2026, 12, 23, 15, 50, tzinfo=timezone.utc)
        midnight_wins = compute_proposal_expires_at(
            cutoff_a=published_late + timedelta(hours=5),
            cutoff_b=published_late + timedelta(hours=6),
            stock_a_measured_at=published_late - timedelta(hours=1),
            stock_b_measured_at=published_late - timedelta(hours=1),
            published_at=published_late,
            timezone_name="Asia/Makassar",
        )
        # Pergantian hari lokal (00:00 WITA = 16:00 UTC) lebih awal dari TTL 30 menit (16:20 UTC).
        self.assertEqual(midnight_wins, datetime(2026, 12, 23, 16, 0, tzinfo=timezone.utc))

        # Kasus TTL 30 menit menang
        published_morning = datetime(2026, 12, 23, 2, 0, tzinfo=timezone.utc)
        ttl_wins = compute_proposal_expires_at(
            cutoff_a=published_morning + timedelta(hours=5),
            cutoff_b=published_morning + timedelta(hours=6),
            stock_a_measured_at=published_morning - timedelta(hours=1),
            stock_b_measured_at=published_morning - timedelta(hours=1),
            published_at=published_morning,
            timezone_name="Asia/Makassar",
        )
        self.assertEqual(ttl_wins, published_morning + timedelta(minutes=30))

        # Kasus kedaluwarsa data 24 jam menang
        freshness_wins = compute_proposal_expires_at(
            cutoff_a=published_morning + timedelta(hours=5),
            cutoff_b=published_morning + timedelta(hours=6),
            stock_a_measured_at=published_morning - timedelta(hours=23, minutes=50),
            stock_b_measured_at=published_morning - timedelta(hours=1),
            published_at=published_morning,
            timezone_name="Asia/Makassar",
        )
        self.assertEqual(freshness_wins, published_morning + timedelta(minutes=10))


if __name__ == "__main__":
    unittest.main()
