"""Pemeriksaan kontrak kerangka awal berbasis Python stdlib (`unittest`).

Dapat dijalankan tanpa memasang pytest/FastAPI/SQLAlchemy:
    python -m unittest discover -s apps/api/tests/unit -p "test_scaffold_contracts.py" -v
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

API_ROOT = Path(__file__).resolve().parents[2]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.agent.constants import (
    MAX_ACTIVE_SECONDS,
    MAX_CANDIDATES,
    MAX_RECOVERY_ATTEMPTS,
    MAX_TOOL_CALLS,
    WORKER_LEASE_SECONDS,
)
from app.agent.tools import (
    ALLOWED_TOOL_NAMES,
    FORBIDDEN_TOOL_NAMES,
    validate_tool_call,
)
from app.domain.simulation import DELAY_VARIATIONS, HORIZON_DAYS
from app.services.idempotency import hash_request_payload


class ScaffoldContractsTest(unittest.TestCase):
    def test_allowed_tools_match_draft_and_exclude_forbidden_actions(self) -> None:
        expected = {
            "plan_task",
            "read_case",
            "request_input",
            "find_candidates",
            "simulate_pair",
            "rank_candidates",
            "create_draft",
            "close_case",
        }
        self.assertEqual(ALLOWED_TOOL_NAMES, expected)
        self.assertTrue(ALLOWED_TOOL_NAMES.isdisjoint(FORBIDDEN_TOOL_NAMES))

    def test_tool_validator_rejects_forbidden_and_missing_args(self) -> None:
        with self.assertRaises(ValueError):
            validate_tool_call("commit_proposal", {"proposal_id": "P1"})
        with self.assertRaises(ValueError):
            validate_tool_call("simulate_pair", {})
        with self.assertRaises(ValueError):
            validate_tool_call("simulate_pair", {"candidate_ref": "   "})
        with self.assertRaises(ValueError):
            validate_tool_call("simulate_pair", {"candidate_ref": 123})
        with self.assertRaises(ValueError):
            validate_tool_call("rank_candidates", {"run_refs": []})
        with self.assertRaises(ValueError):
            validate_tool_call("rank_candidates", {"run_refs": "sim_1"})
        with self.assertRaises(ValueError):
            validate_tool_call("rank_candidates", {"run_refs": ["sim_1", ""]})
        validate_tool_call("simulate_pair", {"candidate_ref": "pair_AB"})
        validate_tool_call("rank_candidates", {"run_refs": ["sim_1", "sim_2"]})
        # plan_task: semua argumen boleh kosong atau tidak ada, tetapi bentuknya tetap dijaga.
        validate_tool_call("plan_task", {})
        validate_tool_call("plan_task", {"excluded_refs": [], "not_allowed": ["PAYMENT"]})
        for bad in (
            {"excluded_refs": "PO-B"},
            {"only_refs": [""]},
            {"excluded_refs": ["PO-B"] * 31},
            {"not_allowed": ["SETUJUI"]},
            {"catatan": "bebas"},
        ):
            with self.assertRaises(ValueError):
                validate_tool_call("plan_task", bad)

    def test_agent_and_simulation_constants_match_draft(self) -> None:
        self.assertEqual(MAX_CANDIDATES, 5)  # Draf Teknis: 2
        self.assertEqual(MAX_TOOL_CALLS, 14)  # Draf Teknis: 10
        self.assertEqual(MAX_ACTIVE_SECONDS, 60)
        self.assertEqual(WORKER_LEASE_SECONDS, 90)
        self.assertEqual(MAX_RECOVERY_ATTEMPTS, 1)
        self.assertEqual(HORIZON_DAYS, 7)
        self.assertEqual(DELAY_VARIATIONS, ((0, 0), (1, 0), (0, 1), (1, 1)))

    def test_idempotency_hash_is_key_order_independent(self) -> None:
        h1 = hash_request_payload({"revision": 3, "choice": "APPROVE"})
        h2 = hash_request_payload({"choice": "APPROVE", "revision": 3})
        h3 = hash_request_payload({"revision": 3, "choice": "REJECT"})
        self.assertEqual(h1, h2)
        self.assertNotEqual(h1, h3)


if __name__ == "__main__":
    unittest.main()
