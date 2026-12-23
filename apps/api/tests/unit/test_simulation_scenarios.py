"""Placeholder paket uji 192 skenario simulasi stok (Draf Teknis 0.1 hlm. 10).

Dilewati (skip) secara jujur sampai:
1. Berkas pendamping `TukarGiliran-Uji-Stok.json` ditambahkan ke `tests/fixtures/`.
2. Logika `app/domain/simulation.py` selesai diimplementasikan.
"""

from __future__ import annotations

import pytest


@pytest.mark.unit
@pytest.mark.skip(
    reason="Setup awal: menunggu TukarGiliran-Uji-Stok.json dan implementasi app/domain/simulation.py."
)
def test_192_scenarios_match_reference_fixture() -> None:
    """Cocokkan lost, excess, end, safe, dan kelas PASS/FRAGILE/FAIL untuk seluruh 24 kasus."""
    raise AssertionError("Placeholder belum dijalankan.")
