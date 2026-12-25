#!/usr/bin/env bash
# Uji peramban alur tiga pihak: PostgreSQL sekali pakai, API, pekerja MODEL TIRUAN (MOCK), dan web.
# API memakai role database terbatas `repasok_api`. Gemini tidak pernah dipanggil.
# Argumen diteruskan ke Playwright.
#   bash scripts/uji-operasional.sh              # api dan web dijalankan dari komputer ini
#   UJI_IMAGE=1 bash scripts/uji-operasional.sh  # api dan web dari citra server (tahap `prod`)
#   UJI_ON_DEMAND=1 bash scripts/uji-operasional.sh  # tanpa pekerja: api menjalankan agen saat diminta
# Prasyarat: Docker, apps/api/.venv, apps/web/node_modules, dan Chromium Playwright
# (atau PLAYWRIGHT_CHANNEL=msedge). Port 3110, 8010, dan 55440 harus kosong.
set -euo pipefail
cd "$(dirname "$0")/.."
PY="$PWD/apps/api/.venv/bin/python"
[ -x "$PY" ] || PY="$PWD/apps/api/.venv/Scripts/python.exe"
LOG="${LOG_DIR:-$(mktemp -d)}"
IMAGE="${UJI_IMAGE:-}"
ON_DEMAND="${UJI_ON_DEMAND:-}"
[ -z "$IMAGE" ] || [ -z "$ON_DEMAND" ] || { echo "Pilih salah satu: UJI_IMAGE atau UJI_ON_DEMAND."; exit 1; }
DB=repasok-uji-e2e
NET=repasok-uji-net
API=repasok-uji-api
WEB=repasok-uji-web
rahasia() { "$PY" -c "import secrets; print(secrets.token_hex(16))"; }

export GEMINI_API_KEY= APP_ENV=local ALLOW_DEMO_SEED=true MSYS_NO_PATHCONV=1
export DEMO_PASSWORD SESSION_SECRET DATABASE_URL WORKER_DATABASE_URL E2E_PYTHON
unset MIGRATION_DATABASE_URL
DEMO_PASSWORD="$(rahasia)"
SESSION_SECRET="$(rahasia)$(rahasia)"
SANDI_DB="$(rahasia)"
# Pemilik skema: untuk migrasi dan reset data oleh tes. `api` dan pekerja memakai role terbatas.
DATABASE_URL="postgresql+psycopg://postgres:$SANDI_DB@127.0.0.1:55440/repasok_test"
export ALLOWED_ORIGINS=http://localhost:3110
export MOCK_FAIL_FILE="$PWD/apps/web/test-results/model-gagal" # dibuat dan dihapus oleh tes

PIDS=()
bersihkan() {
  kill "${PIDS[@]}" 2>/dev/null || true
  docker rm -f "$DB" >/dev/null 2>&1 || true
  if [ -n "$IMAGE" ]; then
    docker rm -f "$API" "$WEB" >/dev/null 2>&1 || true
    docker network rm "$NET" >/dev/null 2>&1 || true
  fi
}
trap bersihkan EXIT
tunggu() { for _ in $(seq 1 120); do "$@" >/dev/null 2>&1 && return; sleep 0.5; done; echo "Tidak siap: $*"; tail -20 "$LOG"/*.log; exit 1; }
database() {
  docker run -d --name "$DB" "$@" --tmpfs /var/lib/postgresql/data -e POSTGRES_PASSWORD="$SANDI_DB" \
    -e POSTGRES_DB=repasok_test -p 127.0.0.1:55440:5432 postgres:17-alpine >/dev/null
  tunggu docker exec "$DB" pg_isready -h 127.0.0.1 -U postgres -d repasok_test
}
pekerja_tiruan() { (cd apps/api && exec "$PY" -m tests.mock_worker >"$LOG/worker.log" 2>&1) & PIDS+=($!); }
E2E_PYTHON="$("$PY" -c "import sys; print(sys.executable)")" # jalur asli, juga di Git Bash

if [ -z "$IMAGE" ]; then
  # API_INTERNAL_URL dibaca saat build, bukan saat server dijalankan.
  (cd apps/web && API_INTERNAL_URL=http://127.0.0.1:8010 node node_modules/next/dist/bin/next build >"$LOG/build.log" 2>&1) &
  BUILD=$!
  database
  WORKER_DATABASE_URL="$DATABASE_URL?options=-c%20role%3Drepasok_worker"
  (cd apps/api && "$PY" -m alembic upgrade head >"$LOG/migrasi.log" 2>&1)
  # Mode saat diminta: `api` sendiri yang menjalankan agen tiruan, tanpa proses pekerja.
  APLIKASI=(-m uvicorn app.main:app --port 8010)
  [ -z "$ON_DEMAND" ] || { export AGENT_ON_DEMAND=true; APLIKASI=(-m tests.mock_api); }
  (cd apps/api && DATABASE_URL="$DATABASE_URL?options=-c%20role%3Drepasok_api" exec "$PY" "${APLIKASI[@]}" >"$LOG/api.log" 2>&1) & PIDS+=($!)
  [ -n "$ON_DEMAND" ] || pekerja_tiruan
  wait "$BUILD" || { tail -30 "$LOG/build.log"; exit 1; }
  (cd apps/web && exec node node_modules/next/dist/bin/next start -p 3110 >"$LOG/web.log" 2>&1) & PIDS+=($!)
else
  docker build -t repasok-uji/api apps/api >"$LOG/image-api.log" 2>&1 &
  BUILD_API=$!
  docker build -t repasok-uji/web --build-arg "API_INTERNAL_URL=http://$API:8000" apps/web >"$LOG/image-web.log" 2>&1 &
  BUILD_WEB=$!
  wait "$BUILD_API" || { tail -30 "$LOG/image-api.log"; exit 1; }
  wait "$BUILD_WEB" || { tail -30 "$LOG/image-web.log"; exit 1; }
  docker network create "$NET" >/dev/null
  database --network "$NET"

  # Seperti di server: rilis memasang skema dan login role, lalu layanan memakai role itu.
  SANDI_API="$(rahasia)"
  SANDI_PEKERJA="$(rahasia)"
  PEMILIK="postgresql+psycopg://postgres:$SANDI_DB@$DB:5432/repasok_test"
  SEBAGAI_API="postgresql+psycopg://repasok_api:$SANDI_API@$DB:5432/repasok_test"
  docker run --rm --network "$NET" -e MIGRATION_DATABASE_URL="$PEMILIK" \
    -e API_DB_PASSWORD="$SANDI_API" -e WORKER_DB_PASSWORD="$SANDI_PEKERJA" repasok-uji/api python -m app.release
  demo() {
    docker run --rm --network "$NET" -e APP_ENV=demo -e ALLOW_DEMO_SEED=true -e DEMO_PASSWORD \
      -e MIGRATION_DATABASE_URL="$PEMILIK" repasok-uji/api python -m "$@"
  }
  demo app.seed_demo
  docker run -d --name "$API" --network "$NET" -p 127.0.0.1:8010:8000 -e APP_ENV=demo \
    -e DATABASE_URL="$SEBAGAI_API" -e SESSION_SECRET -e ALLOWED_ORIGINS repasok-uji/api >/dev/null
  docker run -d --name "$WEB" --network "$NET" -p 127.0.0.1:3110:3000 repasok-uji/web >/dev/null
  WORKER_DATABASE_URL="postgresql+psycopg://repasok_worker:$SANDI_PEKERJA@127.0.0.1:55440/repasok_test"
  pekerja_tiruan
fi

tunggu curl -sf http://127.0.0.1:8010/health
tunggu curl -sf http://localhost:3110/login
# `/ready` lewat alamat web: database, migrasi, role terbatas, dan pekerja hidup.
siap() { curl -sf http://localhost:3110/api/v1/ready | grep -q '"status":"ok".*"db_role":"limited"'; }
tunggu siap
echo "ready: $(curl -s http://localhost:3110/api/v1/ready)"
[ -z "$ON_DEMAND" ] || curl -s http://localhost:3110/api/v1/ready | grep -q '"worker":"on_demand"' || { echo "GAGAL: api tidak dalam mode saat diminta"; exit 1; }

if [ -n "$IMAGE" ]; then
  gagal() { echo "GAGAL: $1"; exit 1; }
  [ "$(docker exec "$API" id -u)" != 0 ] || gagal "api berjalan sebagai root"
  [ "$(docker exec "$WEB" id -u)" != 0 ] || gagal "web berjalan sebagai root"
  ! docker exec "$API" python -c "import pytest" >/dev/null 2>&1 || gagal "pytest ada di citra api"
  ! docker exec "$API" test -e /app/tests || gagal "folder tes ada di citra api"
  demo app.reset_demo --yes
  echo "citra: api uid $(docker exec "$API" id -u), web uid $(docker exec "$WEB" id -u), tanpa pytest dan folder tes"
  docker image ls --format '{{.Repository}} {{.Size}}' | grep '^repasok-uji/'
fi

cd apps/web
PLAYWRIGHT_BASE_URL=http://localhost:3110 node node_modules/@playwright/test/cli.js test operasional --workers=1 "$@"
