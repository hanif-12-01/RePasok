"""Kontrak request/response Pydantic v2 untuk `/api/v1` (Draf Teknis 0.1 hlm. 8)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import AwareDatetime, BaseModel, Field, StringConstraints

# Batas kolom Integer PostgreSQL; di atas ini ditolak sebagai 422, bukan galat database.
MAX_INT = 2_147_483_647

Role = Literal["DISTRIBUTOR", "STORE"]
OrderStatus = Literal["ALLOCATED", "PAID", "LABELED", "LOADED"]
JobStatus = Literal[
    "QUEUED",
    "RUNNING",
    "WAITING_INPUT",
    "COMPLETED",
    "CLOSED",
    "INCOMPLETE",
    "FAILED",
    "CANCELLED",
]

# Teks tanpa karakter NUL (PostgreSQL menolaknya) dan tanpa spasi tepi.
Str32 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=32, pattern=r"^[^\x00]*$")]
Str64 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64, pattern=r"^[^\x00]*$")]
Str128 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128, pattern=r"^[^\x00]*$")]


class ErrorResponse(BaseModel):
    code: str
    message: str
    trace_id: str


# --- Autentikasi ---


class LoginRequest(BaseModel):
    username: Str64
    password: str = Field(min_length=1, max_length=256)


class AuthResponse(BaseModel):
    user_id: str
    role: Role
    store_id: str | None
    distributor_id: str
    csrf_token: str


# --- Stok ---


class StockCreateRequest(BaseModel):
    sku: Str64
    available: int = Field(ge=0, le=MAX_INT)
    capacity: int = Field(gt=0, le=MAX_INT)
    daily_demand: int = Field(ge=0, le=MAX_INT)
    unit: Str32
    measured_at: AwareDatetime


class StockItem(BaseModel):
    id: str
    store_id: str
    sku: str
    available: int
    capacity: int
    daily_demand: int
    unit: str
    measured_at: datetime
    revision: int
    is_fresh: bool


class StockListResponse(BaseModel):
    items: list[StockItem]


# --- Slot & pesanan ---


class SlotCreateRequest(BaseModel):
    route_id: Str64
    service: Str64
    eta_date: date
    cutoff_at: AwareDatetime
    cost_idr: int = Field(ge=0, le=MAX_INT)


class SlotResponse(BaseModel):
    id: str
    distributor_id: str
    route_id: str
    service: str
    eta_date: date
    cutoff_at: datetime
    cost_idr: int
    revision: int


class SlotListItem(SlotResponse):
    order_id: str | None


class SlotListResponse(BaseModel):
    items: list[SlotListItem]


class StoreItem(BaseModel):
    store_id: str


class StoreListResponse(BaseModel):
    items: list[StoreItem]


class OrderCreateRequest(BaseModel):
    store_id: Str64
    sku: Str64
    qty: int = Field(gt=0, le=MAX_INT)
    unit: Str32
    slot_id: Str64
    earliest: date
    latest: date


class OrderPatchRequest(BaseModel):
    # Hak ubah per kolom diperiksa server berdasarkan peran sesi:
    # toko -> opt_in; distributor -> label_status.
    opt_in: bool | None = None
    label_status: OrderStatus | None = None
    expected_revision: int = Field(ge=1, le=MAX_INT)


class OrderSlot(BaseModel):
    id: str
    route_id: str
    service: str
    eta_date: date
    cutoff_at: datetime
    cost_idr: int
    revision: int


class OrderItem(BaseModel):
    id: str
    store_id: str
    sku: str
    qty: int
    unit: str
    status: str
    revision: int
    opt_in: bool
    earliest: date
    latest: date
    slot: OrderSlot


class OrderListResponse(BaseModel):
    items: list[OrderItem]


# --- Analisis ---


class AgentRunResponse(BaseModel):
    mode: Literal["on_demand", "worker"]
    processed: int


class AnalysisCreateRequest(BaseModel):
    order_id: Str64
    goal: Str128


class AnalysisCreateResponse(BaseModel):
    job_id: str
    status: JobStatus


class ToolEvent(BaseModel):
    seq: int
    tool: str
    result_code: str
    occurred_at: datetime


class PendingInput(BaseModel):
    store_id: str
    reason_code: str


class AnalysisPlan(BaseModel):
    """Batasan yang dipahami agen dari instruksi distributor dan ditegakkan server."""

    excluded_store_ids: list[str] = Field(default_factory=list)
    # `only_requested` benar berarti dibatasi pada `only_store_ids`, meski daftarnya kosong.
    only_requested: bool = False
    only_store_ids: list[str] = Field(default_factory=list)
    # Permintaan yang tidak bisa dilakukan agen (mis. APPROVE_OR_COMMIT).
    not_allowed: list[str] = Field(default_factory=list)


class AnalysisStatusResponse(BaseModel):
    job_id: str
    order_id: str
    status: str
    stage: str | None = None
    tools: list[ToolEvent] = Field(default_factory=list)
    reason_code: str | None = None
    proposal_id: str | None = None
    # Status usulan saat ini (mis. DRAFT atau STALE); tugas yang selesai tidak berubah.
    proposal_state: str | None = None
    # Tugas terbaru untuk pesanan dan tujuan yang sama, bila hasil tugas ini tidak berlaku lagi.
    replacement_job_id: str | None = None
    # "MOCK" berarti hasil model tiruan, bukan Gemini. Null bila belum ada peristiwa.
    model_mode: str | None = None
    # Toko yang datanya masih ditunggu.
    pending_inputs: list[PendingInput] = Field(default_factory=list)
    # Instruksi yang diketik distributor; null bila hanya permintaan bawaan.
    instruction: str | None = None
    # Null sampai agen selesai menyusun rencana, atau bila tidak ada instruksi.
    plan: AnalysisPlan | None = None


# --- Usulan ---


class ProposalPublishRequest(BaseModel):
    revision: int = Field(ge=1, le=MAX_INT)


class ProposalDecisionRequest(BaseModel):
    revision: int = Field(ge=1, le=MAX_INT)
    choice: Literal["APPROVE", "REJECT"]


class ProposalDecisionResponse(BaseModel):
    proposal_id: str
    revision: int
    state: str
    my_choice: Literal["APPROVE", "REJECT"]


class ProposalCommitRequest(BaseModel):
    revision: int = Field(ge=1, le=MAX_INT)


class ProposalSummaryResponse(BaseModel):
    proposal_id: str
    revision: int
    state: str
    expires_at: datetime | None = None
    # Bentuknya bergantung peran; lihat docs/api-contract.md.
    my_impact: dict[str, Any] = Field(default_factory=dict)


class ProposalListItem(ProposalSummaryResponse):
    published_at: datetime | None = None


class ProposalListResponse(BaseModel):
    items: list[ProposalListItem]


class ProposalAssignment(BaseModel):
    order_id: str
    slot_id: str
    eta_date: date


class ProposalCommitResponse(BaseModel):
    proposal_id: str
    revision: int
    state: str
    assignments: list[ProposalAssignment]


class ScheduleChange(BaseModel):
    order_id: str
    from_eta_date: date
    to_eta_date: date


class ProposalHistoryEvent(BaseModel):
    occurred_at: datetime
    action: str
    actor_role: Literal["DISTRIBUTOR", "STORE", "SYSTEM"]
    store_id: str | None = None
    choice: Literal["APPROVE", "REJECT"] | None = None
    reason_code: str | None = None
    changes: list[ScheduleChange] = Field(default_factory=list)


class ProposalHistoryResponse(BaseModel):
    proposal_id: str
    state: str
    events: list[ProposalHistoryEvent]
