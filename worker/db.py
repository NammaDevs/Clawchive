"""Synchronous PostgreSQL connection helpers for the worker."""

import os

import psycopg
from psycopg.rows import DictRow, dict_row


def connect() -> psycopg.Connection[DictRow]:
  """Creates a synchronous PostgreSQL connection from DATABASE_URL.

  Raises:
    RuntimeError: If DATABASE_URL is not configured.
  """
  database_url = os.environ.get("DATABASE_URL")
  if not database_url:
    raise RuntimeError("DATABASE_URL environment variable is required")

  return psycopg.Connection[DictRow].connect(
      database_url,
      row_factory=dict_row,
  )
