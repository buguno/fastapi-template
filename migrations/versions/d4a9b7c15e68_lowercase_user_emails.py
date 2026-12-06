"""lowercase user emails

Revision ID: d4a9b7c15e68
Revises: c3f8a2b61d45
Create Date: 2026-12-06 16:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd4a9b7c15e68'
down_revision: Union[str, Sequence[str], None] = 'c3f8a2b61d45'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    connection = op.get_bind()

    duplicates = connection.execute(
        sa.text(
            'SELECT lower(email) FROM users '
            'GROUP BY lower(email) HAVING count(*) > 1'
        )
    ).scalars().all()

    if duplicates:
        raise RuntimeError(
            'Emails that differ only by case must be merged or removed '
            f'before this migration: {duplicates}'
        )

    op.execute('UPDATE users SET email = lower(email)')


def downgrade() -> None:
    """Downgrade schema.

    The original casing is not recoverable, so this is a no-op.
    """
