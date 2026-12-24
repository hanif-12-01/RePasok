"""Penukaran dua slot bergantung pada constraint UNIQUE yang DEFERRABLE."""

from __future__ import annotations

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from app.models.entities import Order

pytestmark = pytest.mark.integration

MOVE = text("UPDATE orders SET slot_id = :slot WHERE id = :id")
DEFER = text("SET CONSTRAINTS uq_orders_slot_id DEFERRED")


def _slots(engine) -> dict[str, str]:
    with engine.connect() as connection:
        rows = connection.execute(select(Order.id, Order.slot_id).where(Order.id.in_(["PO-A", "PO-B"])))
        return dict(rows.all())


def test_swap_needs_deferred_constraint(world):
    original = _slots(world)
    with pytest.raises(IntegrityError), world.begin() as connection:
        connection.execute(MOVE, {"slot": original["PO-B"], "id": "PO-A"})
    assert _slots(world) == original

    with world.begin() as connection:
        connection.execute(DEFER)
        connection.execute(MOVE, {"slot": original["PO-B"], "id": "PO-A"})
        connection.execute(MOVE, {"slot": original["PO-A"], "id": "PO-B"})
    assert _slots(world) == {"PO-A": original["PO-B"], "PO-B": original["PO-A"]}


def test_half_finished_swap_rolls_back_at_commit(world):
    original = _slots(world)
    with pytest.raises(IntegrityError), world.begin() as connection:
        connection.execute(DEFER)
        connection.execute(MOVE, {"slot": original["PO-B"], "id": "PO-A"})
    assert _slots(world) == original
