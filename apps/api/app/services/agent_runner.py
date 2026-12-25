"""Menjalankan agen saat diminta, untuk server tanpa pekerja terus-menerus (mis. Vercel).

Hanya dipakai bila `AGENT_ON_DEMAND=true`. Tugas tetap diklaim dari antrean `agent_jobs` lewat
`WORKER_DATABASE_URL`, jadi beberapa permintaan yang datang bersamaan tidak mengerjakan tugas
yang sama, dan tugas yang terputus diambil lagi setelah sewanya habis.
"""

from __future__ import annotations

import time
from collections.abc import Callable

from app.agent.ports import AgentStore, ModelClient
from app.agent.worker import run_worker_once
from app.config import get_settings

# Satu permintaan harus selesai jauh sebelum batas fungsi 300 detik: satu tugas paling lama
# `MAX_ACTIVE_SECONDS`, dan tugas berikutnya tidak dimulai setelah lewat batas ini.
MAX_JOBS_PER_REQUEST = 3
START_DEADLINE_SECONDS = 150


def get_agent_model() -> ModelClient | None:
    """Dependency FastAPI. `None` di server berpekerja, atau bila model tanpa kunci."""
    settings = get_settings()
    if not (settings.agent_on_demand and settings.gemini_api_key):
        return None
    from app.agent.gemini_client import GeminiManualAdapter

    return GeminiManualAdapter()


def run_pending_jobs(
    store: AgentStore, model: ModelClient, *, monotonic: Callable[[], float] = time.monotonic
) -> int:
    """Proses tugas yang menunggu; kembalikan jumlah yang dikerjakan."""
    started = monotonic()
    processed = 0
    while processed < MAX_JOBS_PER_REQUEST and monotonic() - started < START_DEADLINE_SECONDS:
        if run_worker_once(store, model) is None:
            break
        processed += 1
    return processed
