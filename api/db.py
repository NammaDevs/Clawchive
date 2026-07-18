"""Database pool setup and FastAPI dependencies."""

from collections.abc import AsyncIterator

import asyncpg
from fastapi import Request

from config import settings


async def create_pool() -> asyncpg.Pool:
  """Creates the API's asynchronous PostgreSQL connection pool.

  A zero-sized initial pool lets non-database routes start before a database is
  available; a connection is opened when a database-dependent route needs one.
  """
  return await asyncpg.create_pool(dsn=settings.database_url, min_size=0)


async def get_db(request: Request) -> AsyncIterator[asyncpg.Connection]:
  """Yields a PostgreSQL connection from the application's shared pool."""
  pool: asyncpg.Pool = request.app.state.db_pool
  async with pool.acquire() as connection:
    yield connection
