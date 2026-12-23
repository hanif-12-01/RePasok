"""Pengurutan kandidat pasangan lolos (`PASS`) — kerangka setup awal.

Urutan aturan dari Draf Teknis 0.1 hlm. 6:
1. Penurunan total kekurangan pada jadwal normal (paling besar diutamakan).
2. Penurunan jumlah puncak kelebihan kapasitas tiap toko (paling besar diutamakan).
3. Batas perubahan (`cutoff_at`) paling awal.
4. ID pesanan terkecil (tie-breaker deterministik).
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from app.domain.types import PairSimulationResult


def rank_candidates(
    results: Sequence[PairSimulationResult],
    cutoff_by_order: dict[str, datetime],
) -> list[PairSimulationResult]:
    """Stub: kembalikan daftar kandidat `PASS` terurut deterministik."""
    raise NotImplementedError(
        "Setup awal: logika peringkat kandidat PASS belum diimplementasikan."
    )
