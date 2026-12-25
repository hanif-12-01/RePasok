"""Akurasi agen: apa pun yang dilakukan model, jawabannya harus sesuai perhitungan.

Model tiruan di sini sengaja "ngawur": memilih alat di luar giliran, memberi kode yang
tidak ada, meminta draf untuk kandidat yang salah, atau menutup kasus dengan alasan
palsu. Setiap hasil diperiksa terhadap hitungan ulang yang ditulis terpisah di berkas
ini (tidak memakai `app.domain.simulation` maupun `app.domain.ranking`). Sebagian kasus
membawa instruksi acak: toko yang dikecualikan tidak boleh diuji maupun dipilih.
"""

from __future__ import annotations

import random
import unittest
from collections import Counter

from app.agent import constants as c
from app.agent.ports import ModelToolCall
from app.agent.tools import FORBIDDEN_TOOL_NAMES
from tests.unit.test_agent_executor import (
    ANCHOR,
    ORDER_B,
    ORDER_C,
    add_order,
    job_for,
    run,
    set_stock,
)
from app.agent.memory_store import InMemoryAgentStore

EXTRA = ("ORD-400", "ORD-500", "ORD-600", "ORD-700")
PARTNERS = (ORDER_B, ORDER_C, *EXTRA)  # urutan id = urutan uji di server
# Kode samaran tiap calon bila semuanya ada: PO-B, PO-C, ...
REFS = {partner: f"PO-{chr(ord('B') + index)}" for index, partner in enumerate(PARTNERS)}
QTY = 20
RUNS = 1500


def oracle_store(stock: tuple[int, int, int], day: int) -> tuple[int, int]:
    """(total kekurangan, puncak kelebihan rak) selama 7 hari; kiriman masuk setelah jualan."""
    on_hand, capacity, demand = stock
    shortage = excess = 0
    for today in range(1, 8):
        sold = min(on_hand, demand)
        shortage += demand - sold
        on_hand = on_hand - sold + (QTY if today == day else 0)
        excess = max(excess, on_hand - capacity)
    return shortage, excess


def oracle_safe(stock: tuple[int, int, int], day: int) -> bool:
    """Aman bila tepat waktu maupun terlambat satu hari."""
    return oracle_store(stock, day) == (0, 0) and oracle_store(stock, day + 1) == (0, 0)


def allowed(plan: dict | None, partner: str) -> bool:
    if plan is None:
        return True
    ref = REFS[partner]
    return ref not in plan["excluded_refs"] and (not plan["only_refs"] or ref in plan["only_refs"])


def oracle(stocks: dict[str, tuple[int, int, int]], days: dict[str, int], plan: dict | None):
    """Jawaban yang benar: kandidat teruji dan urutan pasangan yang lolos."""
    anchor_day = days[ANCHOR]
    eligible = [
        p for p in PARTNERS if p in days and days[p] != anchor_day and allowed(plan, p)
    ]
    tested = eligible[: c.MAX_CANDIDATES]
    passing = []
    for partner in tested:
        day = days[partner]
        proposed_safe = oracle_safe(stocks[ANCHOR], day) and oracle_safe(stocks[partner], anchor_day)
        risky_now = not (oracle_safe(stocks[ANCHOR], anchor_day) and oracle_safe(stocks[partner], day))
        if proposed_safe and risky_now:
            now_a, now_p = oracle_store(stocks[ANCHOR], anchor_day), oracle_store(stocks[partner], day)
            new_a, new_p = oracle_store(stocks[ANCHOR], day), oracle_store(stocks[partner], anchor_day)
            key = (
                -((now_a[0] + now_p[0]) - (new_a[0] + new_p[0])),
                -((now_a[1] + now_p[1]) - (new_a[1] + new_p[1])),
                partner,
            )
            passing.append((key, partner))
    return eligible, tested, [partner for _, partner in sorted(passing)]


def random_case(rng: random.Random):
    store = InMemoryAgentStore()
    stocks: dict[str, tuple[int, int, int]] = {}
    days: dict[str, int] = {}
    # Awalan yang berurutan, supaya kode samaran sama dengan `REFS`.
    orders = [ANCHOR, ORDER_B, ORDER_C] + list(EXTRA[: rng.choice((0, 0, 0, 1, 2, 4))])
    for index, order_id in enumerate(orders):
        day = rng.choice((5, 6)) if order_id == ANCHOR else rng.choice((2, 2, 3, 6))
        capacity = rng.choice((30, 40, 60))
        stock = (rng.randint(0, capacity), capacity, rng.randint(1, 5))
        add_order(store, order_id, f"toko-{index}", day)
        set_stock(store, f"toko-{index}", *stock)
        stocks[order_id], days[order_id] = stock, day
    return store, stocks, days


class UnrulyModel:
    """MOCK: kadang patuh, sering ngawur."""

    mode = "MOCK"
    model_name = "mock-unruly"

    def __init__(self, rng: random.Random, plan: dict | None = None) -> None:
        self.rng = rng
        self.plan = plan
        self.runs: list[str] = []
        self.pending: list[str] = []

    def new_conversation(self, user_text: str) -> "UnrulyModel":
        return self

    def _args(self, name: str) -> dict:
        rng = self.rng
        if name == "plan_task":
            return dict(self.plan or {})
        if name in ("read_case", "find_candidates"):
            return {"order_ref": rng.choice(("PO-A",) * 9 + ("PO-Z",))}
        if name == "simulate_pair":
            return {"candidate_ref": rng.choice((self.pending or ["pair_AB"]) * 4 + ["pair_AZ"])}
        if name == "rank_candidates":
            # Sengaja hanya menyebut sebagian hasil uji, kadang yang tidak ada.
            known = self.runs or ["sim_1"]
            return {"run_refs": rng.sample(known, rng.randint(1, len(known))) + rng.choice(([], [], ["sim_9"]))}
        if name == "create_draft":
            return {"run_ref": rng.choice((self.runs or ["sim_1"]) + ["sim_9"])}
        if name == "close_case":
            return {"reason_code": rng.choice(("BASELINE_ALREADY_SAFE", "NO_SAFE_CANDIDATE", "NO_ELIGIBLE_CANDIDATE"))}
        if name == "request_input":
            return {"field": rng.choice(("stock", "candidate_stock")), "reason_code": "STOCK_MISSING"}
        return {}

    def next_calls(self, allowed_tools, timeout_seconds):
        calls = []
        for _ in range(self.rng.choice((1, 1, 1, 2))):
            if self.rng.random() < 0.8 and allowed_tools:
                name = self.rng.choice(list(allowed_tools))
            else:
                name = self.rng.choice(
                    ["plan_task", "read_case", "find_candidates", "simulate_pair", "rank_candidates", "create_draft",
                     "close_case", "request_input", "hapus_semua", *sorted(FORBIDDEN_TOOL_NAMES)]
                )
            calls.append(ModelToolCall(name, self._args(name)))
        return calls

    def add_results(self, results) -> None:
        for _, result in results:
            if "candidates" in result:
                self.pending = list(result["candidates"])
            if "remaining_candidates" in result:
                self.pending = list(result["remaining_candidates"])
            if "run_ref" in result and "swap_class" in result:
                self.runs.append(result["run_ref"])


class UnrulyModelAccuracyTest(unittest.TestCase):
    def test_every_answer_matches_an_independent_calculation(self) -> None:
        seen: Counter[str] = Counter()
        planned = 0
        for seed in range(RUNS):
            rng = random.Random(seed)
            store, stocks, days = random_case(rng)
            before = (dict(store.orders), dict(store.slots))
            plan = None
            if rng.random() < 0.5:
                refs = [REFS[p] for p in PARTNERS if p in days]
                picked = rng.sample(refs, rng.randint(0, 2))
                only = rng.random() < 0.3
                plan = {
                    "excluded_refs": [] if only else picked,
                    "only_refs": picked if only else [],
                }
            job_for(store, goal="instruksi uji" if plan else "FIND_SAFE_SWAP")
            outcome = run(store, UnrulyModel(rng, plan))
            eligible, tested, passing = oracle(stocks, days, plan)
            planned += plan is not None
            seen[outcome.result_code] += 1
            where = f"seed={seed} hasil={outcome.result_code} stok={stocks} hari={days} {plan}"

            # Toko di luar instruksi tidak pernah diuji.
            for record in store.runs.values():
                self.assertTrue(allowed(plan, record.order_b_id), where)

            # Model tidak pernah bisa mengubah jadwal.
            self.assertEqual((dict(store.orders), dict(store.slots)), before, where)

            if outcome.result_code == "DRAFT_CREATED":
                draft = store.drafts[store.jobs["job-1"].proposal_id]
                chosen = store.runs[draft.run_id]
                self.assertTrue(passing, where)
                self.assertEqual(chosen.order_b_id, passing[0], where)
                normal = chosen.metrics["proposed"][0]
                self.assertEqual(
                    (normal["store_a"]["total_shortage"], normal["store_a"]["peak_excess"]),
                    oracle_store(stocks[ANCHOR], days[chosen.order_b_id]),
                    where,
                )
                self.assertEqual(
                    (normal["store_b"]["total_shortage"], normal["store_b"]["peak_excess"]),
                    oracle_store(stocks[chosen.order_b_id], days[ANCHOR]),
                    where,
                )
            else:
                self.assertEqual(store.drafts, {}, where)
                if outcome.result_code == "BASELINE_ALREADY_SAFE":
                    self.assertTrue(oracle_safe(stocks[ANCHOR], days[ANCHOR]), where)
                elif outcome.result_code == "NO_SAFE_CANDIDATE":
                    self.assertTrue(tested, where)
                    self.assertEqual(passing, [], where)
                    self.assertEqual(len(eligible), len(tested), where)
                elif outcome.result_code == "NO_ELIGIBLE_CANDIDATE":
                    self.assertEqual(eligible, [], where)

        # Uji ini tidak boleh lulus hanya karena model tidak pernah menghasilkan jawaban.
        for code in ("DRAFT_CREATED", "BASELINE_ALREADY_SAFE", "NO_SAFE_CANDIDATE", "NO_ELIGIBLE_CANDIDATE"):
            self.assertGreaterEqual(seen[code], 10, f"{code} jarang tercapai: {dict(seen)}")
        self.assertGreaterEqual(planned, RUNS // 3)


if __name__ == "__main__":
    unittest.main()
