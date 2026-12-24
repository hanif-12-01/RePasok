"""Pekerja dengan MODEL TIRUAN (MOCK) untuk uji layar: `python -m tests.mock_worker`.

Memakai antrean, alat, dan database yang sama dengan `app.agent.worker`, tetapi keputusan
model diganti aturan tetap. Gemini tidak pernah dipanggil dan setiap peristiwa berlabel MOCK.
Selama berkas pada `MOCK_FAIL_FILE` ada, model berpura-pura tidak tersedia.
"""

from __future__ import annotations

import os

from app.agent.worker import build_store, run_forever
from app.config import get_settings
from tests.unit.test_agent_executor import PolicyMockModel


class DemoMockModel(PolicyMockModel):
    def next_calls(self, allowed_tools, timeout_seconds):
        if os.path.exists(os.getenv("MOCK_FAIL_FILE", "")):
            raise ConnectionError("Model tiruan sengaja digagalkan.")
        return super().next_calls(allowed_tools, timeout_seconds)


def main() -> None:
    if get_settings().app_env != "local":
        raise SystemExit("Pekerja MOCK hanya untuk APP_ENV=local.")
    print("Pekerja MOCK berjalan (tanpa Gemini).", flush=True)
    run_forever(build_store(), DemoMockModel(), poll_seconds=0.5)


if __name__ == "__main__":
    main()
