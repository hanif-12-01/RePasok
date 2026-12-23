"""Placeholder matriks uji integrasi PostgreSQL (Draf Teknis 0.1 hlm. 10).

Seluruh kasus sengaja diberi `skip` agar tidak memberikan hasil lulus palsu
sebelum database, transaksi pengesahan, autentikasi, dan worker selesai dibangun.
"""

from __future__ import annotations

import pytest


INTEGRATION_CASES = [
    ("missing_data_requests_input", "Agen meminta kolom yang hilang, tidak membuat draf."),
    ("store_b_changes_after_a_approves", "Usulan A-B lama menjadi STALE; pasangan A-C diuji ulang."),
    ("rejection_and_expiry_release_holds", "Satu penolakan atau kedaluwarsa melepas seluruh penahanan."),
    ("concurrent_commit_requests", "Dua klik pengesahan bersamaan hanya menghasilkan satu COMMITTED."),
    ("interrupted_write_rolls_back", "Kegagalan setelah pembaruan pertama mengembalikan kedua slot."),
    ("tenant_and_prompt_injection_boundaries", "Toko A tidak melihat stok B; pesan injeksi diabaikan."),
    ("model_failure_and_replay_label", "Kegagalan model tampil jelas; replay tidak dilabeli eksekusi langsung."),
]


@pytest.mark.integration
@pytest.mark.parametrize("case_id,criteria", INTEGRATION_CASES)
@pytest.mark.skip(
    reason="Setup awal: menunggu PostgreSQL 17, implementasi transaksi pengesahan, dan worker."
)
def test_integration_matrix(case_id: str, criteria: str) -> None:
    _ = (case_id, criteria)
    raise AssertionError("Placeholder belum dijalankan.")
