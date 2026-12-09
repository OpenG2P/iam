"""The IAM migration lock: the start-up step runs between pg_advisory_lock and pg_advisory_unlock."""

from unittest.mock import patch

import pytest

from iam_core.helpers import migration_lock


class _Connection:
    def __init__(self, calls):
        self.calls = calls

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        self.calls.append("closed")
        return False

    async def execute(self, statement, params=None):
        sql = str(statement)
        self.calls.append(("lock" if "pg_advisory_lock" in sql else "unlock", params["key"]))


class _Engine:
    def __init__(self, calls):
        self.calls = calls

    def connect(self):
        return _Connection(self.calls)


def _with_engine(calls):
    engine = _Engine(calls)
    return patch.object(migration_lock, "dbengine", type("Ctx", (), {"get": staticmethod(lambda: engine)}))


@pytest.mark.asyncio
async def test_the_step_runs_while_the_lock_is_held():
    calls = []

    async def step():
        calls.append("step")

    with _with_engine(calls):
        await migration_lock.run_locked(step)
    key = migration_lock.MIGRATION_LOCK_KEY
    assert calls == [("lock", key), "step", ("unlock", key), "closed"]


@pytest.mark.asyncio
async def test_the_lock_is_released_when_the_step_fails():
    calls = []

    async def step():
        calls.append("step")
        raise RuntimeError("seed failed")

    with _with_engine(calls), pytest.raises(RuntimeError, match="seed failed"):
        await migration_lock.run_locked(step)
    key = migration_lock.MIGRATION_LOCK_KEY
    assert calls == [("lock", key), "step", ("unlock", key), "closed"]


def test_the_key_is_a_postgres_bigint():
    assert 0 < migration_lock.MIGRATION_LOCK_KEY < 2**63
