"""Add ezproxy_prefix and openurl_base to users.

Revision ID: e6g4b8c31d5f
Revises: d5f3a7b20c4e
Create Date: 2026-03-06 14:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e6g4b8c31d5f'
down_revision: Union[str, None] = 'd5f3a7b20c4e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('users', sa.Column('ezproxy_prefix', sa.Text(), nullable=True))
    op.add_column('users', sa.Column('openurl_base', sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column('users', 'openurl_base')
    op.drop_column('users', 'ezproxy_prefix')
