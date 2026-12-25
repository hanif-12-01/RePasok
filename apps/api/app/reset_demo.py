"""Kembalikan data demo ke awal: `python -m app.reset_demo --yes`.

Pesanan, slot, stok, analisis, usulan, dan riwayat dihapus lalu diisi ulang dengan tanggal
yang dihitung dari hari ini. Akun dan sesi dipertahankan, jadi penguji tidak perlu masuk ulang.
Hanya untuk database sandbox demo: ditolak bila ada data di luar distributor demo.
"""

from __future__ import annotations

import sys

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.db import get_admin_engine
from app.models import entities as m
from app.seed_demo import DISTRIBUTOR_ID, require_demo_sandbox, write_demo_data

# Tanpa CASCADE: bila kelak ada tabel lain yang merujuk, perintah gagal alih-alih ikut menghapus.
OPERATIONAL_MODELS = (
    m.AgentEvent, m.InputRequest, m.Hold, m.Decision, m.Proposal, m.SimulationRun, m.AgentJob,
    m.AuditEvent, m.IdempotencyRequest, m.StockHead, m.StockSnapshot, m.Order, m.Slot,
)


def reset_demo_data() -> None:
    password = require_demo_sandbox()
    with Session(get_admin_engine()) as db, db.begin():
        for model in (m.Membership, m.Slot):
            foreign = db.scalar(
                select(func.count()).select_from(model).where(model.distributor_id != DISTRIBUTOR_ID)
            )
            if foreign:
                raise RuntimeError("Reset ditolak: database berisi data di luar distributor demo.")
        tables = ", ".join(model.__tablename__ for model in OPERATIONAL_MODELS)
        db.execute(text(f"TRUNCATE {tables}"))
        write_demo_data(db, password)


def main(argv: list[str]) -> None:
    if "--yes" not in argv:
        raise SystemExit("Ini menghapus semua pesanan, analisis, dan usulan demo. Tambahkan --yes.")
    reset_demo_data()
    print("Data demo dikembalikan ke awal; tanggalnya dihitung dari hari ini.")


if __name__ == "__main__":
    main(sys.argv[1:])
