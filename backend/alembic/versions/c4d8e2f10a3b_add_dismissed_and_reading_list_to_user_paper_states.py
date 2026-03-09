"""Add dismissed and reading list columns to user_paper_states.

Revision ID: c4d8e2f10a3b
Revises: b5e2a9c31f7d
Create Date: 2026-03-05 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c4d8e2f10a3b'
down_revision: Union[str, None] = 'b5e2a9c31f7d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('user_paper_states', sa.Column('is_dismissed', sa.Boolean(), nullable=False, server_default='false'))
    op.add_column('user_paper_states', sa.Column('is_in_reading_list', sa.Boolean(), nullable=False, server_default='false'))
    op.add_column('user_paper_states', sa.Column('dismissed_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('user_paper_states', sa.Column('added_to_reading_list_at', sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column('user_paper_states', 'added_to_reading_list_at')
    op.drop_column('user_paper_states', 'dismissed_at')
    op.drop_column('user_paper_states', 'is_in_reading_list')
    op.drop_column('user_paper_states', 'is_dismissed')
