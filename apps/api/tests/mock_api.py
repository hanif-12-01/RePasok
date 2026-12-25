"""`api` yang menjalankan agen saat diminta, dengan MODEL TIRUAN: `python -m tests.mock_api`.

Untuk uji layar mode tanpa pekerja (`UJI_ON_DEMAND=1 scripts/uji-operasional.sh`).
"""

from __future__ import annotations

import os

import uvicorn

from app.config import get_settings
from app.main import app
from app.services.agent_runner import get_agent_model
from tests.mock_worker import DemoMockModel


def main() -> None:
    settings = get_settings()
    if settings.app_env != "local" or not settings.agent_on_demand:
        raise SystemExit("`api` MOCK hanya untuk APP_ENV=local dengan AGENT_ON_DEMAND=true.")
    app.dependency_overrides[get_agent_model] = DemoMockModel
    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("PORT", "8010")))


if __name__ == "__main__":
    main()
