import os
import subprocess
import sys
from pathlib import Path

import pytest
import pytest_asyncio
from sqlalchemy import text

ROOT = Path(__file__).resolve().parent.parent
DROP = text('DROP DATABASE IF EXISTS migration_test')


@pytest_asyncio.fixture
async def migration_database_url(engine):
    """A throwaway database inside the test container."""
    async with engine.connect() as connection:
        autocommit = await connection.execution_options(
            isolation_level='AUTOCOMMIT'
        )
        await autocommit.execute(
            text('DROP DATABASE IF EXISTS migration_test')
        )
        await autocommit.execute(text('CREATE DATABASE migration_test'))

    yield engine.url.set(database='migration_test').render_as_string(
        hide_password=False
    )

    async with engine.connect() as connection:
        autocommit = await connection.execution_options(
            isolation_level='AUTOCOMMIT'
        )
        await autocommit.execute(
            text('DROP DATABASE IF EXISTS migration_test')
        )


def alembic(url: str, *arguments: str) -> subprocess.CompletedProcess:
    # `migrations/env.py` reads `settings.DATABASE_URL` at import time, so
    # the target database has to be chosen through the environment.
    return subprocess.run(  # noqa: S603
        [sys.executable, '-m', 'alembic', *arguments],
        cwd=ROOT,
        env={**os.environ, 'DATABASE_URL': url},
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.asyncio
async def test_migrations_apply_match_the_models_and_roll_back(
    migration_database_url,
):
    upgrade = alembic(migration_database_url, 'upgrade', 'head')
    assert upgrade.returncode == 0, upgrade.stderr

    check = alembic(migration_database_url, 'check')
    assert check.returncode == 0, check.stdout + check.stderr

    downgrade = alembic(migration_database_url, 'downgrade', 'base')
    assert downgrade.returncode == 0, downgrade.stderr

    again = alembic(migration_database_url, 'upgrade', 'head')
    assert again.returncode == 0, again.stderr
