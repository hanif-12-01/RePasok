#!/bin/sh
# Memberi role `repasok_worker` hak login dengan sandi dari env WORKER_DB_PASSWORD.
# Hak tabel diberikan oleh migrasi Alembic 0002, bukan di sini.
#
# Image postgres menjalankan berkas ini HANYA saat volume data masih kosong. Untuk volume
# lama: jalankan migrasi, lalu `ALTER ROLE repasok_worker LOGIN PASSWORD '...'` lewat psql.
#
# Jangan memakai `exit` atau `set -u`: berkas ini bisa di-`source` oleh entrypoint image.
if [ -n "${WORKER_DB_PASSWORD:-}" ]; then
    psql -v ON_ERROR_STOP=1 -v pw="$WORKER_DB_PASSWORD" \
        --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
CREATE ROLE repasok_worker LOGIN PASSWORD :'pw';
SQL
else
    echo "WORKER_DB_PASSWORD kosong: role repasok_worker tidak diberi login." >&2
fi
