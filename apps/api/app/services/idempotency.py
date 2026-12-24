"""Aturan `Idempotency-Key` (Draf Teknis 0.1 hlm. 8) — bagian murni tanpa dependensi.

- Wajib pada setiap permintaan `POST` dan `PATCH` bisnis.
- Kunci unik per `(actor_id, operation, idempotency_key)` di tabel `requests`.
- Kunci + isi payload sama -> kembalikan respons tersimpan sebelumnya.
- Kunci sama + isi payload berbeda -> balas HTTP `409 Conflict`.

Penyimpanan di database ada di `app/services/idempotency_store.py`.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any


def hash_request_payload(payload: dict[str, Any]) -> str:
    """Hash kanonis JSON payload untuk mendeteksi pemakaian ulang kunci dengan isi berbeda."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
