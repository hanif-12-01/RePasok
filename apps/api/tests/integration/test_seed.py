from __future__ import annotations

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.entities import Membership, Order, Slot, StockHead, StockSnapshot, User
from app.seed_demo import seed_demo_data

pytestmark = pytest.mark.integration


def test_seed_is_idempotent(clean_db):
    def counts():
        with Session(clean_db) as db:
            return [
                db.scalar(select(func.count()).select_from(model))
                for model in (User, Membership, Slot, Order, StockHead, StockSnapshot)
            ]

    seed_demo_data()
    assert counts() == [4, 4, 3, 3, 3, 3]
    seed_demo_data()
    assert counts() == [4, 4, 3, 3, 3, 3]
