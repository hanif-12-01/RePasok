#!/usr/bin/env bash
# Uji peramban alur tiga pihak: PostgreSQL sekali pakai, API, pekerja MODEL TIRUAN (MOCK), dan web.
# Gemini tidak pernah dipanggil. Argumen diteruskan ke Playwright.
#   bash scripts/uji-operasional.sh
# Prasyarat: Docker, apps/api/.venv, apps/web/node_modules, dan Chromium Playwright
# (atau PLAYWRIGHT_CHANNEL=msedge). Port 3110, 8010, dan 55440 harus kosong.
set -euo pipefail
cd "$(dirname "$0")/.."
PY="$PWD/apps/api/.venv/bin/python"
[ -x "$PY" ] || PY="$PWD/apps/api/.venv/Scripts/python.exe"
LOG="${LOG_DIR:-$(mktemp -d)}"
DB=repasok-uji-e2e
rahasia() { "$PY" -c "import secrets; print(secrets.token_hex(16))"; }

export GEMINI_API_KEY= APP_ENV=local ALLOW_DEMO_SEED=true MSYS_NO_PATHCONV=1
export DEMO_PASSWORD SESSION_SECRET DATABASE_URL WORKER_DATABASE_URL E2E_PYTHON
DEMO_PASSWORD="$(rahasia)"
SESSION_SECRET="$(rahasia)$(rahasia)"
SANDI_DB="$(rahasia)"
DATABASE_URL="postgresql+psycopg://postgres:$SANDI_DB@127.0.0.1:55440/repasok_test"
WORKER_DATABASE_URL="$DATABASE_URL?options=-c%20role%3Drepasok_worker"
export ALLOWED_ORIGINS=http://localhost:3110
export MOCK_FAIL_FILE="$PWD/apps/web/test-results/model-gagal" # dibuat dan dihapus oleh tes

PIDS=()
bersihkan() {
  kill "${PIDS[@]}" 2>/dev/null || true
  docker rm -f "$DB" >/dev/null 2>&1 || true
}
trap bersihkan EXIT
tunggu() { for _ in $(seq 1 80); do "$@" >/dev/null 2>&1 && return; sleep 0.5; done; echo "Tidak siap: $*"; tail -20 "$LOG"/*.log; exit 1; }

docker run -d --name "$DB" --tmpfs /var/lib/postgresql/data -e POSTGRES_PASSWORD="$SANDI_DB" \
  -e POSTGRES_DB=repasok_test -p 127.0.0.1:55440:5432 postgres:17-alpine >/dev/null
# API_INTERNAL_URL dibaca saat build, bukan saat server dijalankan.
(cd apps/web && API_INTERNAL_URL=http://127.0.0.1:8010 node node_modules/next/dist/bin/next build >"$LOG/build.log" 2>&1) &
BUILD=$!
tunggu docker exec "$DB" pg_isready -h 127.0.0.1 -U postgres -d repasok_test
cd apps/api
"$PY" -m alembic upgrade head >"$LOG/migrasi.log" 2>&1
E2E_PYTHON="$("$PY" -c "import sys; print(sys.executable)")" # jalur asli, juga di Git Bash
"$PY" -m uvicorn app.main:app --port 8010 >"$LOG/api.log" 2>&1 & PIDS+=($!)
"$PY" -m tests.mock_worker >"$LOG/worker.log" 2>&1 & PIDS+=($!)
cd ../web
wait "$BUILD" || { tail -30 "$LOG/build.log"; exit 1; }
node node_modules/next/dist/bin/next start -p 3110 >"$LOG/web.log" 2>&1 & PIDS+=($!)
tunggu curl -sf http://127.0.0.1:8010/health
tunggu curl -sf http://localhost:3110/login
PLAYWRIGHT_BASE_URL=http://localhost:3110 node node_modules/@playwright/test/cli.js test operasional --workers=1 "$@"
