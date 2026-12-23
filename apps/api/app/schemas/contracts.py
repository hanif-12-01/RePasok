"""Kontrak request/response Pydantic v2 untuk `/api/v1` (Draf Teknis 0.1 hlm. 8)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    code: str
    message: str
    trace_id: str


class StockCreateRequest(BaseModel):
    sku: str = Field(min_length=1, max_length=64)
    available: int = Field(ge=0)
    capacity: int = Field(gt=0)
    daily_demand: int = Field(ge=0)
    unit: str = Field(min_length=1, max_length=32)
    measured_at: datetime


class SlotCreateRequest(BaseModel):
    route_id: str = Field(min_length=1, max_length=64)
    service: str = Field(min_length=1, max_length=64)
    eta_date: date
    cutoff_at: datetime
    cost_idr: int = Field(ge=0)


class OrderCreateRequest(BaseModel):
    store_id: str = Field(min_length=1, max_length=64)
    sku: str = Field(min_length=1, max_length=64)
    qty: int = Field(gt=0)
    unit: str = Field(min_length=1, max_length=32)
    slot_id: str = Field(min_length=1, max_length=64)
    earliest: date
    latest: date


class OrderPatchRequest(BaseModel):
    # Hak ubah per kolom wajib diperiksa server berdasarkan peran sesi:
    # toko -> opt_in; distributor -> label_status.
    opt_in: bool | None = None
    label_status: str | None = None
    expected_revision: int = Field(ge=1)


class AnalysisCreateRequest(BaseModel):
    order_id: str = Field(min_length=1, max_length=64)
    goal: str = Field(min_length=1, max_length=128)


class AnalysisStatusResponse(BaseModel):
    job_id: str
    status: str
    stage: str | None = None
    tools: list[dict[str, Any]] = Field(default_factory=list)
    reason_code: str | None = None
    proposal_id: str | None = None


class ProposalDecisionRequest(BaseModel):
    revision: int = Field(ge=1)
    choice: Literal["APPROVE", "REJECT"]


class ProposalDecisionResponse(BaseModel):
    proposal_id: str
    revision: int
    state: str
    my_choice: Literal["APPROVE", "REJECT"]


class ProposalCommitRequest(BaseModel):
    revision: int = Field(ge=1)


class ProposalSummaryResponse(BaseModel):
    proposal_id: str
    revision: int
    state: str
    expires_at: datetime | None = None
    my_impact: dict[str, Any] = Field(default_factory=dict)
