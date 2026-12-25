"""Proses pekerja terpisah: `python -m app.agent.worker`.

Alur (Draf Teknis 0.1 hlm. 3, 4, 5, dan 11): klaim satu tugas dengan sewa 90 detik,
jalankan percakapan model dengan eksekusi fungsi manual, berhenti pada draf, penutupan,
WAITING_INPUT, atau batas. Tidak ada status yang disimpan di proses ini antar tugas.

Belum ada: pembersihan `holds` kedaluwarsa.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from datetime import datetime, timezone

from app.agent import constants as c
from app.agent.executor import ANCHOR_REF, JobOutcome, ToolExecutor
from app.agent.ports import AgentStore, JobRecord, LeaseLost, ModelClient
from app.config import get_settings

logger = logging.getLogger(__name__)

# Teks tetap: `job.goal` dan teks bebas lain tidak pernah dikirim ke model.
USER_GOAL = f"Cari jadwal aman untuk {ANCHOR_REF}. Mulai dengan read_case."


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def run_job(
    store: AgentStore,
    model: ModelClient,
    job: JobRecord,
    *,
    policy_version: str,
    now: Callable[[], datetime] = _utcnow,
    monotonic: Callable[[], float] = time.monotonic,
) -> JobOutcome:
    """Jalankan satu tugas yang sudah diklaim."""
    try:
        executor = ToolExecutor(
            store,
            job,
            policy_version=policy_version,
            model_mode=model.mode,
            now=now,
            monotonic=monotonic,
        )
        try:
            conversation = None
            while executor.preflight():
                try:
                    if conversation is None:
                        conversation = model.new_conversation(USER_GOAL)
                    calls = conversation.next_calls(
                        executor.allowed_tools(), executor.remaining_seconds()
                    )
                except Exception as exc:  # layanan model gagal
                    # Hanya jenis galat dan kode HTTP; pesan mentah tidak disimpan.
                    code = getattr(exc, "code", None)
                    logger.warning("Panggilan model gagal: %s %s", type(exc).__name__, code)
                    # 504 = Google memutus karena sisa waktu yang dikirim SDK sudah habis.
                    timed_out = code == 504 or executor.remaining_seconds() <= 0
                    executor.finalize(
                        c.JOB_STATUS_INCOMPLETE if timed_out else c.JOB_STATUS_FAILED,
                        "TIME_LIMIT" if timed_out else "MODEL_UNAVAILABLE",
                        tool="model_call",
                        payload={
                            "error_type": type(exc).__name__,
                            "http_code": code if isinstance(code, int) else None,
                        },
                    )
                    break
                if not calls:
                    executor.finalize(c.JOB_STATUS_INCOMPLETE, "MODEL_NO_TOOL_CALL")
                    break
                results = []
                for call in calls:
                    results.append((call, executor.execute(call.name, call.args)))
                    if executor.outcome:
                        break
                if not executor.outcome:
                    conversation.add_results(results)
        except LeaseLost:
            raise
        except Exception:
            logger.exception("Galat internal pada tugas %s", job.job_id)
            executor.finalize(c.JOB_STATUS_FAILED, "INTERNAL_ERROR")
    except LeaseLost:
        # Dibatalkan atau diambil alih: hasil percobaan ini diabaikan.
        current = store.get_job(job.job_id)
        return JobOutcome(current.status if current else c.JOB_STATUS_CANCELLED, "LEASE_LOST")
    assert executor.outcome is not None
    return executor.outcome


def run_worker_once(
    store: AgentStore,
    model: ModelClient,
    *,
    policy_version: str | None = None,
    now: Callable[[], datetime] = _utcnow,
    monotonic: Callable[[], float] = time.monotonic,
) -> JobOutcome | None:
    """Klaim dan proses maksimal satu tugas. `None` bila antrean kosong."""
    job = store.claim_job(now(), c.WORKER_LEASE_SECONDS, c.MAX_RECOVERY_ATTEMPTS)
    if job is None:
        return None
    return run_job(
        store,
        model,
        job,
        policy_version=policy_version or get_settings().policy_version,
        now=now,
        monotonic=monotonic,
    )


def run_forever(store: AgentStore, model: ModelClient, *, poll_seconds: float = 2.0) -> None:
    last_beat = float("-inf")
    while True:
        if time.monotonic() - last_beat >= c.HEARTBEAT_SECONDS:
            store.heartbeat(_utcnow(), model.mode)
            last_beat = time.monotonic()
        if run_worker_once(store, model) is None:
            time.sleep(poll_seconds)


def build_store() -> AgentStore:
    """Penyimpanan PostgreSQL dengan koneksi least-privilege (`WORKER_DATABASE_URL`)."""
    from app.agent.sql_store import SqlAgentStore
    from app.db import get_worker_engine

    settings = get_settings()
    return SqlAgentStore(
        get_worker_engine(),
        timezone_name=settings.default_timezone,
        policy_version=settings.policy_version,
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    if not get_settings().gemini_api_key:
        # Jangan mengklaim tugas bila model tidak bisa dipanggil.
        raise SystemExit("GEMINI_API_KEY belum tersedia; worker tidak dijalankan.")
    from app.agent.gemini_client import GeminiManualAdapter

    run_forever(build_store(), GeminiManualAdapter())


if __name__ == "__main__":
    main()
