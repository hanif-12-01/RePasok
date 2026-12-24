"""Pekerja dengan MODEL TIRUAN (MOCK) untuk uji layar: `python -m tests.mock_worker`.

Memakai antrean, alat, dan database yang sama dengan `app.agent.worker`, tetapi keputusan
model diganti aturan tetap. Gemini tidak pernah dipanggil dan setiap peristiwa berlabel MOCK.
"""

from __future__ import annotations

from app.agent.worker import build_store, run_forever
from app.config import get_settings
from tests.unit.test_agent_executor import PolicyMockModel


def main() -> None:
    if get_settings().app_env != "local":
        raise SystemExit("Pekerja MOCK hanya untuk APP_ENV=local.")
    print("Pekerja MOCK berjalan (tanpa Gemini).", flush=True)
    run_forever(build_store(), PolicyMockModel(), poll_seconds=0.5)


if __name__ == "__main__":
    main()
