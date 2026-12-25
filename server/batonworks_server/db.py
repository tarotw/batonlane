from importlib.resources import files

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from . import config

# Advisory lock keys. Any constants work as long as they stay the same across replicas.
LOCK_MIGRATE, LOCK_CLAIM = 710_001, 710_002

pool: ConnectionPool | None = None


def open_pool() -> None:
    global pool
    pool = ConnectionPool(
        config.DATABASE_URL,
        min_size=1,
        max_size=config.POOL_SIZE,
        kwargs={"row_factory": dict_row},
        open=False,
    )
    pool.open(wait=True, timeout=60)
    with pool.connection() as c:
        c.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_MIGRATE,))
        c.execute(files(__package__).joinpath("schema.sql").read_text())


def close_pool() -> None:
    if pool:
        pool.close()


def tx():
    """A connection whose block is one transaction: commit on success, roll back on error."""
    assert pool is not None
    return pool.connection()
