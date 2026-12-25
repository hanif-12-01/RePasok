# Citra Python bersama untuk layanan `api` dan `worker`.
# Versi dependensi mengikuti `uv.lock`. Tahap terakhir (`prod`) adalah bawaan `docker build`.

FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml uv.lock alembic.ini ./

# Pengembangan dan uji (dipakai compose.yaml): dengan dependensi uji dan folder tes.
FROM base AS dev
RUN pip install --no-cache-dir uv \
    && uv export --locked --extra dev --no-emit-project -o /tmp/requirements.txt \
    && pip install --no-cache-dir -r /tmp/requirements.txt
COPY app ./app
COPY migrations ./migrations
COPY tests ./tests
RUN pip install --no-cache-dir --no-deps .
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

# Server: tanpa alat uji, berjalan sebagai pengguna biasa.
# Perintah lain dari citra yang sama: `python -m app.release` (sebelum menjalankan),
# `python -m app.agent.worker`, dan `python -m app.reset_demo --yes`.
FROM base AS prod
RUN pip install --no-cache-dir uv \
    && uv export --locked --no-emit-project -o /tmp/requirements.txt \
    && pip install --no-cache-dir -r /tmp/requirements.txt \
    && pip uninstall -y uv \
    && rm /tmp/requirements.txt
COPY app ./app
COPY migrations ./migrations
RUN pip install --no-cache-dir --no-deps . \
    && useradd --system --uid 10001 --no-create-home repasok
USER repasok
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn app.main:app --host \"${HOST:-0.0.0.0}\" --port \"${PORT:-8000}\""]
