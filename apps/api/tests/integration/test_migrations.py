from __future__ import annotations

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.base import Base
from app.models.entities import Membership
from app.services.common import utc_now

from .conftest import add_account

pytestmark = pytest.mark.integration


def test_upgrade_downgrade_roundtrip(engine, alembic_config):
    command.downgrade(alembic_config, "base")
    assert set(inspect(engine).get_table_names()) <= {"alembic_version"}
    command.upgrade(alembic_config, "head")
    assert set(Base.metadata.tables) <= set(inspect(engine).get_table_names())
    with engine.connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []


def test_distributor_membership_cannot_be_duplicated(clean_db):
    with Session(clean_db) as db, db.begin():
        add_account(db, "distributor", "DISTRIBUTOR", "dist-1", None)
    with pytest.raises(IntegrityError), Session(clean_db) as db, db.begin():
        db.add(
            Membership(
                id="member-ganda",
                user_id="user-distributor",
                distributor_id="dist-1",
                store_id=None,
                role="DISTRIBUTOR",
                created_at=utc_now(),
            )
        )
