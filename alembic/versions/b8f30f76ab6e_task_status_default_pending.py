"""task status default pending

Revision ID: b8f30f76ab6e
Revises: 4e93d00fb814
Create Date: 2026-12-10 20:13:32.270328

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b8f30f76ab6e'
down_revision: Union[str, Sequence[str], None] = '4e93d00fb814'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.alter_column('tasks', 'status', server_default=sa.text("'pending'::taskstatus"))


def downgrade() -> None:
    """Downgrade schema."""
    op.alter_column('tasks', 'status', server_default=sa.text("'opened'::taskstatus"))
