"""Data demo sintetis: `python -m app.seed_demo`.

Draf Teknis 0.1 hlm. 2, 5, 11:
- Hanya pada lingkungan `local`/`demo` dengan `ALLOW_DEMO_SEED=true`.
- Satu distributor, toko A–F, akun `distributor` dan `toko_a` sampai `toko_f`
  dengan sandi dari env `DEMO_PASSWORD` (tidak pernah dicetak).
- Hari ke-1 = hari ini di Asia/Makassar. Slot A tiba hari ke-6; B sampai F hari ke-2.
- Lima calon pasangan A: B terbaik, C dan D juga aman, E berisiko bila kiriman telat,
  F kehabisan stok bila kirimannya diundur.

Idempoten: baris yang sudah ada tidak diubah (kecuali sandi demo yang tidak lagi cocok), jadi
tanggal dan waktu stok TIDAK ikut bergeser saat dijalankan ulang di hari lain.
Belum ada pemisahan data per sesi penguji.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_admin_engine
from app.models.entities import Membership, Order, Slot, StockHead, StockSnapshot, User
from app.services.common import local_date, utc_now
from app.services.security import hash_password, verify_password

ALLOWED_SEED_ENVS = frozenset({"local", "demo"})
MIN_DEMO_PASSWORD_LENGTH = 8

DISTRIBUTOR_ID = "dist-demo"
SKU = "SKU-DEMO-01"
UNIT = "unit"
ROUTE_ID = "RUTE-KUPANG"
SERVICE = "REGULER"
COST_IDR = 150_000
ORDER_QTY = 20


@dataclass(frozen=True)
class DemoStore:
    key: str
    available: int
    capacity: int
    daily_demand: int
    delivery_day: int


DEMO_STORES: tuple[DemoStore, ...] = (
    DemoStore("a", available=12, capacity=30, daily_demand=4, delivery_day=6),
    DemoStore("b", available=30, capacity=40, daily_demand=2, delivery_day=2),
    DemoStore("c", available=28, capacity=40, daily_demand=2, delivery_day=2),
    DemoStore("d", available=26, capacity=40, daily_demand=2, delivery_day=2),
    DemoStore("e", available=32, capacity=40, daily_demand=5, delivery_day=2),
    DemoStore("f", available=8, capacity=40, daily_demand=3, delivery_day=2),
)


def demo_slot(store: DemoStore, today: date, timezone_name: str) -> Slot:
    # Batas perubahan: akhir hari ke-1, sebelum kiriman tercepat (hari ke-2).
    cutoff = datetime.combine(today, time(23, 59), tzinfo=ZoneInfo(timezone_name)).astimezone(timezone.utc)
    return Slot(
        id=f"slot-{store.key}-demo",
        distributor_id=DISTRIBUTOR_ID,
        route_id=ROUTE_ID,
        service=SERVICE,
        eta_date=today + timedelta(days=store.delivery_day - 1),
        cutoff_at=cutoff,
        cost_idr=COST_IDR,
        revision=1,
    )


def demo_order(store: DemoStore, today: date) -> Order:
    return Order(
        id=f"PO-{store.key.upper()}",
        store_id=f"store-{store.key}",
        sku=SKU,
        qty=ORDER_QTY,
        unit=UNIT,
        slot_id=f"slot-{store.key}-demo",
        status="ALLOCATED",
        revision=1,
        # Data sintetis: semua toko dianggap sudah bersedia ditawari tanggal lain.
        opt_in=True,
        earliest=today,
        latest=today + timedelta(days=6),
    )


def demo_snapshot(store: DemoStore, now: datetime) -> StockSnapshot:
    return StockSnapshot(
        id=f"snap-{store.key}-demo",
        store_id=f"store-{store.key}",
        sku=SKU,
        available=store.available,
        capacity=store.capacity,
        daily_demand=store.daily_demand,
        unit=UNIT,
        measured_at=now,
        revision=1,
        created_at=now,
    )


def _ensure_account(
    db: Session, username: str, role: str, store_id: str | None, password: str, now: datetime
) -> None:
    user = db.scalars(select(User).where(User.username == username)).first()
    if user is None:
        user = User(id=f"user-{username}", username=username, password_hash=hash_password(password), created_at=now)
        db.add(user)
        db.flush()
    elif not verify_password(password, user.password_hash):
        user.password_hash = hash_password(password)
    if db.get(Membership, f"member-{username}") is None:
        db.add(
            Membership(
                id=f"member-{username}",
                user_id=user.id,
                distributor_id=DISTRIBUTOR_ID,
                store_id=store_id,
                role=role,
                created_at=now,
            )
        )


def require_demo_sandbox() -> str:
    """Pastikan ini sandbox demo dan kembalikan sandi akun demo."""
    settings = get_settings()
    if settings.app_env not in ALLOWED_SEED_ENVS or not settings.allow_demo_seed:
        raise RuntimeError(
            "Seed demo ditolak: wajib APP_ENV in {'local', 'demo'} dan ALLOW_DEMO_SEED=true."
        )
    password = os.getenv("DEMO_PASSWORD", "")
    if len(password) < MIN_DEMO_PASSWORD_LENGTH:
        raise RuntimeError(
            f"Seed demo ditolak: DEMO_PASSWORD wajib diisi, minimal {MIN_DEMO_PASSWORD_LENGTH} karakter."
        )
    return password


def write_demo_data(db: Session, password: str) -> None:
    """Tambahkan baris demo yang belum ada, dalam transaksi milik pemanggil."""
    settings = get_settings()
    now = utc_now()
    today = local_date(now, settings.default_timezone)
    _ensure_account(db, "distributor", "DISTRIBUTOR", None, password, now)
    for store in DEMO_STORES:
        _ensure_account(db, f"toko_{store.key}", "STORE", f"store-{store.key}", password, now)

        slot = demo_slot(store, today, settings.default_timezone)
        if db.get(Slot, slot.id) is None:
            db.add(slot)
            db.flush()

        order = demo_order(store, today)
        if db.get(Order, order.id) is None:
            db.add(order)

        head = db.scalars(
            select(StockHead).where(StockHead.store_id == f"store-{store.key}", StockHead.sku == SKU)
        ).first()
        if head is None:
            snapshot = demo_snapshot(store, now)
            db.add(snapshot)
            db.flush()
            db.add(
                StockHead(
                    id=f"head-{store.key}-demo",
                    store_id=snapshot.store_id,
                    sku=SKU,
                    current_snapshot_id=snapshot.id,
                    revision=1,
                    updated_at=now,
                )
            )


def seed_demo_data() -> None:
    password = require_demo_sandbox()
    with Session(get_admin_engine()) as db, db.begin():
        write_demo_data(db, password)


if __name__ == "__main__":
    seed_demo_data()
    accounts = ", ".join(f"toko_{store.key}" for store in DEMO_STORES)
    print(f"Seed demo selesai: distributor, {accounts} (sandi dari DEMO_PASSWORD).")
