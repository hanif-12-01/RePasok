"""Pemeriksaan sandi role saat rilis dan tanda hidup pekerja, tanpa database."""

from __future__ import annotations

import pytest

from app import release
from app.agent import worker
from app.agent.memory_store import InMemoryAgentStore


@pytest.mark.parametrize("value", ["", "pendek", "CHANGE_ME_sandi_yang_panjang"])
def test_release_refuses_weak_role_passwords(monkeypatch, value):
    monkeypatch.setenv("API_DB_PASSWORD", "a" * 32)
    monkeypatch.setenv("WORKER_DB_PASSWORD", value)
    with pytest.raises(SystemExit, match="WORKER_DB_PASSWORD"):
        release.role_passwords()


def test_release_reads_both_role_passwords(monkeypatch):
    monkeypatch.setenv("API_DB_PASSWORD", "a" * 32)
    monkeypatch.setenv("WORKER_DB_PASSWORD", "b" * 32)
    assert release.role_passwords() == {"repasok_api": "a" * 32, "repasok_worker": "b" * 32}


def test_worker_reports_alive_before_claiming_work(monkeypatch):
    class Stop(Exception):
        pass

    def stop(*_args, **_kwargs):
        raise Stop

    class Model:
        mode = "MOCK"

    store = InMemoryAgentStore()
    monkeypatch.setattr(worker, "run_worker_once", stop)
    with pytest.raises(Stop):
        worker.run_forever(store, Model())
    assert store.last_heartbeat[1] == "MOCK"
