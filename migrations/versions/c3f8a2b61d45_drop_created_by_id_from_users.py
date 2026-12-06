"""drop created_by_id from users

Revision ID: c3f8a2b61d45
Revises: a1c4e7d90b32
Create Date: 2026-12-06 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c3f8a2b61d45'
down_revision: Union[str, Sequence[str], None] = 'a1c4e7d90b32'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.drop_constraint(
        'fk_users_created_by_id_users', 'users', type_='foreignkey'
    )
    op.drop_column('users', 'created_by_id')


def downgrade() -> None:
    """Downgrade schema."""
    op.add_column(
        'users', sa.Column('created_by_id', sa.Integer(), nullable=True)
    )
    op.create_foreign_key(
        'fk_users_created_by_id_users',
        'users',
        'users',
        ['created_by_id'],
        ['id'],
        ondelete='SET NULL',
    )
