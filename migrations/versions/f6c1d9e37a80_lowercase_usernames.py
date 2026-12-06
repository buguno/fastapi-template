"""lowercase usernames

Revision ID: f6c1d9e37a80
Revises: e5b0c8d26f79
Create Date: 2026-12-06 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f6c1d9e37a80'
down_revision: Union[str, Sequence[str], None] = 'e5b0c8d26f79'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    connection = op.get_bind()

    duplicates = connection.execute(
        sa.text(
            'SELECT lower(username) FROM users '
            'GROUP BY lower(username) HAVING count(*) > 1'
        )
    ).scalars().all()

    if duplicates:
        raise RuntimeError(
            'Usernames that differ only by case must be merged or removed '
            f'before this migration: {duplicates}'
        )

    op.execute('UPDATE users SET username = lower(username)')
    op.create_check_constraint(
        'ck_users_username_lowercase', 'users', 'username = lower(username)'
    )


def downgrade() -> None:
    """Downgrade schema.

    The original casing is not recoverable, so only the constraint is dropped.
    """
    op.drop_constraint('ck_users_username_lowercase', 'users', type_='check')
