"""add exclude_from_home to user_subscriptions

Revision ID: a3f1c8d92b4e
Revises: 497608ca8f98
Create Date: 2026-03-05 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a3f1c8d92b4e'
down_revision: Union[str, None] = '497608ca8f98'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'user_subscriptions',
        sa.Column('exclude_from_home', sa.Boolean(), server_default='false', nullable=False),
    )


def downgrade() -> None:
    op.drop_column('user_subscriptions', 'exclude_from_home')
