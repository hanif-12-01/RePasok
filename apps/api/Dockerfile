# Citra Python bersama untuk layanan `api` dan `worker`.
# Versi dependensi mengikuti `uv.lock`.

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml uv.lock alembic.ini ./
RUN pip install --no-cache-dir uv \
    && uv export --locked --extra dev --no-emit-project -o /tmp/requirements.txt \
    && pip install --no-cache-dir -r /tmp/requirements.txt

COPY app ./app
COPY migrations ./migrations
COPY tests ./tests
RUN pip install --no-cache-dir --no-deps .

# Jalankan sebagai user non-root pada konfigurasi final.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
