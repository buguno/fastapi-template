"""make user timestamps timezone aware

Revision ID: b8e3f5a7c214
Revises: a7d2e4f8b913
Create Date: 2026-12-07 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b8e3f5a7c214'
down_revision: Union[str, Sequence[str], None] = 'a7d2e4f8b913'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COLUMNS = ('created_at', 'updated_at')

# The old columns were `timestamp without time zone` filled by `now()`, which
# Postgres cast using the TimeZone setting of the session that wrote them.
# Reading them back with the server's current TimeZone is the closest guess;
# if your sessions used another zone, `SET TIME ZONE '<zone>'` before running.
USING = "{column} AT TIME ZONE current_setting('TimeZone')"


def upgrade() -> None:
    """Upgrade schema."""
    for column in COLUMNS:
        op.alter_column(
            'users',
            column,
            type_=sa.DateTime(timezone=True),
            existing_type=sa.DateTime(),
            existing_nullable=False,
            existing_server_default=sa.text('now()'),
            postgresql_using=USING.format(column=column),
        )


def downgrade() -> None:
    """Downgrade schema."""
    for column in COLUMNS:
        op.alter_column(
            'users',
            column,
            type_=sa.DateTime(),
            existing_type=sa.DateTime(timezone=True),
            existing_nullable=False,
            existing_server_default=sa.text('now()'),
            postgresql_using=USING.format(column=column),
        )
