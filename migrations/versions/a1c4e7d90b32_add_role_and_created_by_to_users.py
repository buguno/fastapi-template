"""add role and created_by to users

Revision ID: a1c4e7d90b32
Revises: b69ce2122752
Create Date: 2026-12-05 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a1c4e7d90b32'
down_revision: Union[str, Sequence[str], None] = 'b69ce2122752'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        'users',
        sa.Column(
            'role',
            sa.Enum(
                'SYSADMIN', 'USER', name='userrole', native_enum=False,
                length=20,
            ),
            server_default='USER',
            nullable=False,
        ),
    )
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


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        'fk_users_created_by_id_users', 'users', type_='foreignkey'
    )
    op.drop_column('users', 'created_by_id')
    op.drop_column('users', 'role')
