"""Kerangka penanganan `Idempotency-Key` (Draf Teknis 0.1 hlm. 8).

Aturan target:
- Wajib pada setiap permintaan `POST` dan `PATCH`.
- Kunci unik per `(actor_id, operation, idempotency_key)` di tabel `requests`.
- Kunci + isi payload sama -> kembalikan respons tersimpan sebelumnya.
- Kunci sama + isi payload berbeda -> balas HTTP `409 Conflict`.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any


def hash_request_payload(payload: dict[str, Any]) -> str:
    """Hash kanonis JSON payload untuk mendeteksi pemakaian ulang kunci dengan isi berbeda."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def lookup_or_store_idempotency(*args: Any, **kwargs: Any) -> dict[str, Any] | None:
    """Stub: baca/simpan kunci pengulangan dalam transaksi DB."""
    raise NotImplementedError(
        "Setup awal: penyimpanan idempotency tabel `requests` belum diimplementasikan."
    )
