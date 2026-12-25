"""Server tanpa pekerja terus-menerus: `POST /agent/run`, `/ready`, dan database layanan terkelola."""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app import release
from app.config import get_settings
from app.services import readiness
from app.services.agent_runner import get_agent_model
from tests.unit.test_agent_executor import PolicyMockModel

pytestmark = pytest.mark.integration


def as_role(database_url: str, role: str) -> str:
    url = make_url(database_url).update_query_dict({"options": f"-c role={role}"})
    return url.render_as_string(hide_password=False)


@pytest.fixture
def on_demand(login, database_url, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)  # Gemini tidak boleh terpanggil
    monkeypatch.setenv("WORKER_DATABASE_URL", as_role(database_url, "repasok_worker"))
    monkeypatch.setenv("AGENT_ON_DEMAND", "true")
    get_settings.cache_clear()
    return login


def use_mock_model(user) -> None:
    user.client.app.dependency_overrides[get_agent_model] = PolicyMockModel


def queue_analysis(distributor) -> str:
    response = distributor.post("/analyses", {"order_id": "PO-A", "goal": "Cari jadwal aman"})
    assert response.status_code == 202, response.text
    return response.json()["job_id"]


def test_the_analysis_waits_until_someone_runs_the_agent(on_demand):
    distributor = on_demand("distributor")
    job_id = queue_analysis(distributor)
    assert distributor.get(f"/analyses/{job_id}").json()["status"] == "QUEUED"

    use_mock_model(distributor)
    run = distributor.post("/agent/run")
    assert (run.status_code, run.json()) == (200, {"mode": "on_demand", "processed": 1})
    status = distributor.get(f"/analyses/{job_id}").json()
    assert (status["status"], status["model_mode"]) == ("COMPLETED", "MOCK")
    assert status["proposal_id"]
    assert distributor.post("/agent/run").json()["processed"] == 0


def test_a_store_can_wake_the_agent_but_a_stranger_cannot(on_demand):
    toko = on_demand("toko_a")
    use_mock_model(toko)
    assert toko.post("/agent/run").json() == {"mode": "on_demand", "processed": 0}
    assert toko.client.post("/api/v1/agent/run").status_code == 403  # tanpa token CSRF
    toko.client.cookies.clear()
    assert toko.post("/agent/run").status_code == 401


def test_without_a_model_the_job_stays_queued(on_demand):
    distributor = on_demand("distributor")
    job_id = queue_analysis(distributor)
    response = distributor.post("/agent/run")
    assert (response.status_code, response.json()["code"]) == (503, "MODEL_UNAVAILABLE")
    assert distributor.get(f"/analyses/{job_id}").json()["status"] == "QUEUED"


def test_with_a_worker_the_endpoint_does_nothing(login):
    distributor = login("distributor")
    use_mock_model(distributor)
    job_id = queue_analysis(distributor)
    assert distributor.post("/agent/run").json() == {"mode": "worker", "processed": 0}
    assert distributor.get(f"/analyses/{job_id}").json()["status"] == "QUEUED"


def test_ready_reports_the_on_demand_agent(on_demand, database_url, monkeypatch):
    distributor = on_demand("distributor")
    without_model = distributor.get("/ready").json()
    assert (without_model["status"], without_model["worker"], without_model["model_mode"]) == (
        "degraded", "on_demand", None,
    )
    use_mock_model(distributor)
    ready = distributor.get("/ready").json()
    assert (ready["status"], ready["worker"], ready["model_mode"], ready["db_role"]) == (
        "ok", "on_demand", "MOCK", "limited",
    )
    # Di luar komputer pengembang, koneksi agen yang berhak penuh ditolak.
    monkeypatch.setenv("WORKER_DATABASE_URL", database_url)
    monkeypatch.setenv("APP_ENV", "demo")
    get_settings.cache_clear()
    assert distributor.get("/ready").status_code == 503


def test_an_owner_that_is_not_superuser_is_not_reported_as_limited(world, database_url):
    """Pemilik skema di layanan terkelola (mis. `postgres` di Supabase) bukan superuser."""
    owner = make_url(database_url).username
    with world.begin() as connection:
        connection.execute(text("CREATE ROLE uji_pemilik NOLOGIN"))
        connection.execute(text(f'GRANT "{owner}" TO uji_pemilik'))
    engine = create_engine(as_role(database_url, "uji_pemilik"))
    try:
        with Session(engine) as db:
            assert readiness._db_role(db) == "owner"
    finally:
        engine.dispose()
        with world.begin() as connection:
            connection.execute(text("DROP ROLE uji_pemilik"))


def test_release_closes_the_data_api_to_tables(world):
    roles = ["uji_anon", "uji_authenticated"]
    with world.begin() as connection:
        for role in roles:
            connection.execute(text(f"CREATE ROLE {role} NOLOGIN"))
        # Seperti bawaan Supabase: hak penuh atas tabel yang ada dan tabel baru.
        connection.execute(text("GRANT ALL ON ALL TABLES IN SCHEMA public TO uji_anon, uji_authenticated"))
        connection.execute(
            text("ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO uji_anon, uji_authenticated")
        )
    try:
        assert release.revoke_data_api_access(world, [*roles, "role_tidak_ada"]) == roles
        with world.begin() as connection:
            connection.execute(text("CREATE TABLE tabel_baru_uji (id integer)"))
            allowed = [
                (role, table, privilege)
                for role in roles
                for table in ("users", "sessions", "tabel_baru_uji")
                for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE")
                if connection.scalar(
                    text("SELECT has_table_privilege(:r, :t, :p)"),
                    {"r": role, "t": table, "p": privilege},
                )
            ]
            assert allowed == []
            connection.execute(text("DROP TABLE tabel_baru_uji"))
    finally:
        with world.begin() as connection:
            for role in roles:
                connection.execute(text(f"DROP OWNED BY {role}"))
                connection.execute(text(f"DROP ROLE {role}"))


def test_release_notices_tables_hidden_by_row_level_security(world):
    assert release.tables_hidden_by_rls(world) == []
    with world.begin() as connection:
        connection.execute(text("ALTER TABLE orders ENABLE ROW LEVEL SECURITY"))
    try:
        assert release.tables_hidden_by_rls(world) == ["orders"]
    finally:
        with world.begin() as connection:
            connection.execute(text("ALTER TABLE orders DISABLE ROW LEVEL SECURITY"))
