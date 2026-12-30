"""add ocean_do model (table already exists)

Revision ID: 6e622bbd9324
Revises: 0002_create_notes
Create Date: 2026-12-30

The ``ocean_do`` table and its indexes were created via a one-off SQL
script (4.3M rows imported from RODCCS_DO2.nc) before this model existed.
This migration is intentionally a NO-OP: we only register the model in
``Base.metadata`` so Alembic can track the table going forward. The
autogenerate step initially wanted to DROP the three manual indexes
(``idx_ocean_do_location``, ``idx_ocean_do_year``, ``idx_ocean_do_do_value``)
because they were not declared on the model; that drop has been removed
here and the indexes are now declared in the model instead.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '6e622bbd9324'
down_revision: Union[str, Sequence[str], None] = '0002_create_notes'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema.

    NO-OP: ocean_do table and indexes already exist (created manually).
    """
    pass


def downgrade() -> None:
    """Downgrade schema.

    NO-OP: nothing to roll back.
    """
    pass
