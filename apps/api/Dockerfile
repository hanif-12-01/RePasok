# Citra Python bersama untuk layanan `api` dan `worker` — Draf Setup Awal.
# Belum pernah di-build; versi dependensi masih target awal dan perlu dikunci
# setelah pengujian instalasi (Draf Teknis 0.1 hlm. 3 dan 11).

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# TODO: Ganti instalasi editable ini dengan lockfile setelah versi dikunci.
COPY pyproject.toml alembic.ini ./
COPY app ./app
COPY migrations ./migrations
COPY tests ./tests

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir ".[dev]"

# Jalankan sebagai user non-root pada konfigurasi final.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
