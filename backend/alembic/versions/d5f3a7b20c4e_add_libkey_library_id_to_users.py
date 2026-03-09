"""Add libkey_library_id to users.

Revision ID: d5f3a7b20c4e
Revises: c4d8e2f10a3b
Create Date: 2026-03-06 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd5f3a7b20c4e'
down_revision: Union[str, None] = 'c4d8e2f10a3b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('users', sa.Column('libkey_library_id', sa.String(50), nullable=True))


def downgrade() -> None:
    op.drop_column('users', 'libkey_library_id')
