"""Agen saat diminta: batas satu permintaan dan kapan model boleh disiapkan."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import create_app
from app.services import agent_runner


def test_one_request_stops_at_an_empty_queue_a_job_limit_and_a_deadline(monkeypatch):
    outcomes = iter([object(), object(), None])
    monkeypatch.setattr(agent_runner, "run_worker_once", lambda store, model: next(outcomes))
    assert agent_runner.run_pending_jobs(None, None) == 2

    monkeypatch.setattr(agent_runner, "run_worker_once", lambda store, model: object())
    assert agent_runner.run_pending_jobs(None, None) == agent_runner.MAX_JOBS_PER_REQUEST

    clock = iter([0.0, 0.0, agent_runner.START_DEADLINE_SECONDS + 1.0])
    assert agent_runner.run_pending_jobs(None, None, monotonic=lambda: next(clock)) == 1


def test_the_api_prepares_no_model_when_a_worker_does_the_work(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "kunci-palsu-untuk-uji")
    monkeypatch.delenv("AGENT_ON_DEMAND", raising=False)
    get_settings.cache_clear()
    try:
        assert agent_runner.get_agent_model() is None
    finally:
        get_settings.cache_clear()


def test_answers_are_marked_as_not_to_be_cached():
    client = TestClient(create_app())
    for path in ("/health", "/api/v1/alamat-tidak-ada"):
        assert client.get(path).headers["cache-control"] == "no-store"
