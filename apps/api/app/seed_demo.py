"""Kerangka skrip data demo: `python -m app.seed_demo`.

Draf Teknis 0.1 hlm. 11:
- Hanya boleh dijalankan pada lingkungan khusus demo (`local`/`demo`) dengan `ALLOW_DEMO_SEED=true`.
- Rencana isi: 1 distributor, akun toko A/B/C, 2 tanggal, 3 alokasi, data terisolasi per sesi penguji.
- TODO: Konfirmasi skema isolasi data per sesi penguji sebelum menulis seed nyata.
"""

from __future__ import annotations

from app.config import get_settings


ALLOWED_SEED_ENVS = frozenset({"local", "demo"})


def seed_demo_data() -> None:
    settings = get_settings()
    if settings.app_env not in ALLOWED_SEED_ENVS or not settings.allow_demo_seed:
        raise RuntimeError(
            "Seed demo ditolak: wajib APP_ENV in {'local', 'demo'} dan ALLOW_DEMO_SEED=true."
        )

    raise NotImplementedError(
        "Setup awal: seed demo (distributor, toko A/B/C, slot, pesanan sintetis) "
        "belum diimplementasikan."
    )


if __name__ == "__main__":
    seed_demo_data()
