"""Start-up table creation and seeding, one IAM service at a time.

Every IAM service creates or seeds tables in the shared IAM database when it
starts (``migrate_database``). Two starting together (the staff API's replicas,
a rolling upgrade, the staff and bene APIs, or the agent API seeding while the
staff API is still creating tables) would run ``CREATE TYPE`` / ``CREATE TABLE``
or the seed inserts at the same moment; one fails ("duplicate key value
violates unique constraint pg_type_typname_nsp_index") and leaves the database
half created. A Postgres advisory lock held for the whole step makes them take
turns: the next one waits, then finds the tables and rows already there.
"""

import asyncio
from typing import Awaitable, Callable

from openg2p_fastapi_common.context import dbengine
from sqlalchemy import text

# One key for every IAM service: they share the database. Any fixed 64-bit value
# works; this one is "IAM_MIGR" in ASCII.
MIGRATION_LOCK_KEY = 0x49414D5F4D494752


async def run_locked(step: Callable[[], Awaitable[None]]) -> None:
    """Run ``step`` while holding the IAM migration lock (waiting for it if another service has it)."""
    async with dbengine.get().connect() as lock_connection:
        await lock_connection.execute(text("SELECT pg_advisory_lock(:key)"), {"key": MIGRATION_LOCK_KEY})
        try:
            await step()
        finally:
            await lock_connection.execute(
                text("SELECT pg_advisory_unlock(:key)"), {"key": MIGRATION_LOCK_KEY}
            )


def migrate_locked(step: Callable[[], Awaitable[None]]) -> None:
    """The sync entry point for ``migrate_database``: ``step`` under the lock, in its own event loop."""
    asyncio.run(run_locked(step))
