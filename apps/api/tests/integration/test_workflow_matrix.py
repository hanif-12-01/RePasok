"""Sisa matriks uji integrasi (Draf Teknis 0.1 hlm. 10) yang belum ditulis.

Data B berubah, penolakan/kedaluwarsa, dua klik bersamaan, dan penulisan terputus
sudah diuji di `test_proposals.py`. Kasus di bawah sengaja `skip` agar tidak
memberikan hasil lulus palsu.
"""

from __future__ import annotations

import pytest


INTEGRATION_CASES = [
    ("missing_data_requests_input", "Agen meminta kolom yang hilang, tidak membuat draf."),
    ("tenant_and_prompt_injection_boundaries", "Toko A tidak melihat stok B; pesan injeksi diabaikan."),
    ("model_failure_and_replay_label", "Kegagalan model tampil jelas; replay tidak dilabeli eksekusi langsung."),
]


@pytest.mark.integration
@pytest.mark.parametrize("case_id,criteria", INTEGRATION_CASES)
@pytest.mark.skip(reason="Belum ditulis sebagai uji integrasi ujung ke ujung.")
def test_integration_matrix(case_id: str, criteria: str) -> None:
    _ = (case_id, criteria)
    raise AssertionError("Placeholder belum dijalankan.")
