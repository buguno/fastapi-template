"""add lowercase email check to users

Revision ID: e5b0c8d26f79
Revises: d4a9b7c15e68
Create Date: 2026-12-06 17:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'e5b0c8d26f79'
down_revision: Union[str, Sequence[str], None] = 'd4a9b7c15e68'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_check_constraint(
        'ck_users_email_lowercase', 'users', 'email = lower(email)'
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('ck_users_email_lowercase', 'users', type_='check')
