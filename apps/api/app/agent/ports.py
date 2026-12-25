"""Port akses data dan port model untuk pekerja agen (stdlib + `app.domain.types`).

Executor dan worker hanya mengenal antarmuka di berkas ini. Implementasi:
`sql_store.py` (PostgreSQL) dan `memory_store.py` (tes).

Kontrak umum `AgentStore`:
- Semua penulisan menerima `JobLease` (job_id + nomor percobaan) sebagai pagar:
  pekerja yang sewanya sudah diambil alih wajib mendapat `LeaseLost`.
- `create_draft_once`, `request_input`, `close_case`, `finish_job` mengubah status
  tugas dan melepas sewa dalam SATU transaksi, dan hanya berlaku saat status RUNNING.
- `save_simulation_run` juga hanya berlaku saat RUNNING; `record_event` hanya memeriksa
  nomor percobaan (peristiwa penutup ditulis setelah status berubah).
- Worker tidak pernah mengubah `orders` atau `slots`.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol

from app.domain.types import DeliverySlot, OrderRecord, StockState


class LeaseLost(RuntimeError):
    """Tugas sudah dibatalkan, selesai, atau diambil alih; hasil pekerja ini diabaikan."""


class StaleData(RuntimeError):
    """Fakta berubah di dalam transaksi penulisan draf; tidak ada yang ditulis."""


@dataclass(frozen=True)
class JobRecord:
    job_id: str
    order_id: str  # pesanan jangkar
    goal: str
    input_version: str  # versi data milik pesanan jangkar saja
    status: str
    attempts: int
    lease_until: datetime | None
    trace_id: str
    created_at: datetime
    proposal_id: str | None = None
    result_code: str | None = None


@dataclass(frozen=True)
class JobLease:
    job_id: str
    attempt: int


@dataclass(frozen=True)
class OrderBundle:
    order: OrderRecord
    slot: DeliverySlot
    stock: StockState | None  # None = snapshot belum ada / tidak lengkap
    on_hold: bool = False  # sudah masuk penahanan aktif
    stock_issue: str | None = None  # alasan snapshot ditolak, mis. STOCK_UNIT_MISMATCH


@dataclass(frozen=True)
class CaseData:
    """Potret terkini untuk satu tugas.

    `orders` memuat pesanan jangkar DAN semua pesanan aktif ber-SKU sama milik toko
    mana pun yang terkait (termasuk yang terkunci), supaya aturan satu kiriman per
    toko per SKU bisa diperiksa.
    """

    anchor_order_id: str
    anchor_version: str
    timezone_name: str
    orders: tuple[OrderBundle, ...]
    rejected_partner_order_ids: frozenset[str] = frozenset()


@dataclass(frozen=True)
class SimulationRunRecord:
    run_id: str
    job_id: str
    order_a_id: str
    order_b_id: str
    input_version: str  # versi pasangan (compute_input_version)
    policy_version: str
    base_date: str  # ISO, tanggal lokal tujuan
    snapshot_ids: dict[str, str]  # order_id -> snapshot_id
    order_revisions: dict[str, int]
    slot_versions: dict[str, int]  # order_id -> revisi slot
    swap_class: str
    reason_code: str | None
    metrics: dict[str, Any]  # proyeksi harian: {"baseline": [...], "proposed": [...]}
    created_at: datetime


@dataclass(frozen=True)
class EventRecord:
    seq: int
    stage: str
    input_version: str
    tool: str
    result_code: str
    payload: dict[str, Any]  # hanya hasil tersaring (kode samaran)
    occurred_at: datetime


@dataclass(frozen=True)
class InputRequest:
    order_id: str
    store_id: str  # penerima dipilih server, bukan model
    field: str
    reason_code: str


class AgentStore(Protocol):
    def heartbeat(self, now_utc: datetime, model_mode: str) -> None:
        """Catat bahwa pekerja masih hidup dan model apa yang dipakainya."""
        ...

    def claim_job(
        self, now_utc: datetime, lease_seconds: int, max_recovery_attempts: int
    ) -> JobRecord | None:
        """Ambil atomik satu tugas QUEUED, atau RUNNING yang sewanya habis.

        `attempts` naik 1 tiap klaim. Tugas habis sewa dengan
        `attempts > max_recovery_attempts` ditandai FAILED/RECOVERY_EXHAUSTED.
        """
        ...

    def get_job(self, job_id: str) -> JobRecord | None: ...

    def load_case(self, order_id: str, now_utc: datetime) -> CaseData | None:
        """`anchor_version` HARUS dihitung dengan rumus yang sama seperti pembuat tugas:
        `app.services.job_versioning.compute_order_input_version` memakai tanggal lokal
        `now_utc` di `timezone_name` dan `policy_version` yang sama dengan worker.
        """
        ...

    def list_events(self, job_id: str) -> Sequence[EventRecord]:
        """Urut menurut `seq`."""
        ...

    def record_event(self, lease: JobLease, event: EventRecord) -> None: ...

    def save_simulation_run(self, lease: JobLease, run: SimulationRunRecord) -> None:
        """Selalu baris baru; hasil lama tidak ditimpa."""
        ...

    def create_draft_once(
        self,
        lease: JobLease,
        run_id: str,
        now_utc: datetime,
        verify: Callable[[CaseData], bool],
    ) -> str:
        """Simpan draf DRAFT, tandai tugas COMPLETED, kembalikan proposal_id.

        Di dalam transaksi yang sama, muat ulang `CaseData` (setelah mengunci sumber
        stok) dan panggil `verify`; bila False, lempar `StaleData` tanpa menulis.

        Idempoten per tugas. Bila sudah ada DRAFT dengan versi pasangan yang sama,
        draf itu dipakai ulang (tidak diduplikasi). Tidak membuat holds.
        """
        ...

    def request_input(self, lease: JobLease, requests: Sequence[InputRequest]) -> None:
        """Simpan pertanyaan, status WAITING_INPUT, lepas sewa."""
        ...

    def close_case(self, lease: JobLease, reason_code: str) -> None:
        """Status CLOSED tanpa perubahan jadwal."""
        ...

    def finish_job(self, lease: JobLease, status: str, result_code: str) -> None:
        """Untuk INCOMPLETE, FAILED, CANCELLED."""
        ...


# --- Port model -----------------------------------------------------------------


@dataclass(frozen=True)
class ModelToolCall:
    name: str
    args: dict[str, Any] = field(default_factory=dict)
    call_id: str | None = None


class ModelConversation(Protocol):
    def next_calls(
        self, allowed_tools: Sequence[str], timeout_seconds: float
    ) -> list[ModelToolCall]: ...

    def add_results(self, results: Sequence[tuple[ModelToolCall, dict[str, Any]]]) -> None: ...


class ModelClient(Protocol):
    mode: str  # "LIVE" hanya untuk panggilan Gemini nyata; selain itu "MOCK"
    model_name: str

    def new_conversation(self, user_text: str) -> ModelConversation: ...
