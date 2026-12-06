"""add token_version to users

Revision ID: a7d2e4f8b913
Revises: f6c1d9e37a80
Create Date: 2026-12-06 19:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a7d2e4f8b913'
down_revision: Union[str, Sequence[str], None] = 'f6c1d9e37a80'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        'users',
        sa.Column(
            'token_version', sa.Integer(), server_default='0', nullable=False
        ),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('users', 'token_version')
