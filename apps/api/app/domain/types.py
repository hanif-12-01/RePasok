"""Tipe kontrak domain murni (Python stdlib) — RePasok (sebelumnya TukarGiliran; Setup Awal).

Mengacu pada Draf Teknis 0.1 hlm. 5–7.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum


class SwapClass(StrEnum):
    PASS = "PASS"
    FRAGILE = "FRAGILE"
    FAIL = "FAIL"


class ProposalState(StrEnum):
    DRAFT = "DRAFT"
    PENDING = "PENDING"
    READY = "READY"
    COMMITTED = "COMMITTED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    STALE = "STALE"


class DecisionChoice(StrEnum):
    APPROVE = "APPROVE"
    REJECT = "REJECT"


@dataclass(frozen=True)
class StockState:
    store_id: str
    sku: str
    snapshot_id: str
    available: int
    capacity: int
    daily_demand: int
    measured_at: datetime
    revision: int


@dataclass(frozen=True)
class DeliverySlot:
    slot_id: str
    distributor_id: str
    route_id: str
    service: str
    eta_date: date
    cutoff_at: datetime
    cost_idr: int
    revision: int


@dataclass(frozen=True)
class OrderRecord:
    order_id: str
    store_id: str
    sku: str
    qty: int
    unit: str
    slot_id: str
    status: str
    revision: int
    opt_in: bool
    earliest: date
    latest: date


@dataclass(frozen=True)
class DailyProjection:
    day_index: int
    opening_stock: int
    demand: int
    fulfilled: int
    shortage: int
    arrivals: int
    closing_stock: int
    excess_over_capacity: int


@dataclass(frozen=True)
class StoreScenarioMetrics:
    store_id: str
    total_shortage: int
    peak_excess: int
    ending_stock: int
    safe: bool
    days: tuple[DailyProjection, ...]


@dataclass(frozen=True)
class DelayScenarioResult:
    delay_a_days: int
    delay_b_days: int
    store_a: StoreScenarioMetrics
    store_b: StoreScenarioMetrics
    safe: bool


@dataclass(frozen=True)
class PairSimulationResult:
    policy_version: str
    input_version: str
    order_a_id: str
    order_b_id: str
    swap_class: SwapClass
    reason_code: str | None
    baseline_scenarios: tuple[DelayScenarioResult, ...]
    proposed_scenarios: tuple[DelayScenarioResult, ...]
