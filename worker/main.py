"""Long-running worker that processes queued media-ingestion jobs."""

import json
import logging
import os
import sys
import time
from dataclasses import dataclass
from typing import Any

import psycopg
from psycopg.rows import DictRow

from .db import connect
from .process_job import process_job as download_media


LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class Job:
  """A job claimed from the database queue."""

  id: str
  payload: dict[str, Any]


def configure_logging() -> None:
  """Configures structured logs for stdout."""
  logging.basicConfig(
      level=logging.INFO,
      format="%(message)s",
      stream=sys.stdout,
  )


def log_event(event: str, **fields: object) -> None:
  """Writes one structured worker event to stdout."""
  LOGGER.info(json.dumps({"event": event, **fields}, default=str))


def get_poll_seconds() -> float:
  """Returns the configured polling interval in seconds.

  Raises:
    ValueError: If WORKER_POLL_SECONDS is not a positive number.
  """
  poll_seconds = float(os.environ.get("WORKER_POLL_SECONDS", "5"))
  if poll_seconds <= 0:
    raise ValueError("WORKER_POLL_SECONDS must be greater than zero")
  return poll_seconds


def claim_pending_job(connection: psycopg.Connection[DictRow]) -> Job | None:
  """Claims one pending job without blocking other workers.

  The transaction commits before the job is processed so another worker cannot
  claim it while slow work is underway.
  """
  with connection.transaction():
    row = connection.execute(
        """
        WITH next_job AS (
          SELECT id, payload
          FROM jobs
          WHERE status = 'pending'
          ORDER BY created_at
          FOR UPDATE SKIP LOCKED
          LIMIT 1
        )
        UPDATE jobs
        SET status = 'processing', updated_at = NOW()
        FROM next_job
        WHERE jobs.id = next_job.id
        RETURNING jobs.id, jobs.payload
        """
    ).fetchone()

  if row is None:
    return None

  job = Job(id=str(row["id"]), payload=row["payload"])
  log_event("job_status_changed", job_id=job.id, status="processing")
  return job


def mark_job_status(
    connection: psycopg.Connection[DictRow],
    job_id: str,
    status: str,
    error: str | None = None,
) -> None:
  """Updates a job's final status and optional error message."""
  connection.execute(
      """
      UPDATE jobs
      SET status = %s, error = %s, updated_at = NOW()
      WHERE id = %s
      """,
      (status, error, job_id),
  )
  connection.commit()
  log_event("job_status_changed", job_id=job_id, status=status, error=error)


def process_job(
    connection: psycopg.Connection[DictRow], job: Job
) -> None:
  """Downloads the job's media and records its metadata."""
  log_event("job_processing", job_id=job.id, payload=job.payload)
  download_media(connection, job.id, job.payload)


def run_worker() -> None:
  """Polls the queue forever and isolates failures to individual jobs."""
  poll_seconds = get_poll_seconds()
  log_event("worker_started", poll_seconds=poll_seconds)

  connection: psycopg.Connection[DictRow] | None = None
  while True:
    try:
      if connection is None or connection.closed:
        connection = connect()
        log_event("database_connected")

      active_connection = connection
      job = claim_pending_job(active_connection)
      if job is not None:
        try:
          process_job(active_connection, job)
          mark_job_status(active_connection, job.id, "done")
        except Exception as error:  # pylint: disable=broad-exception-caught
          LOGGER.exception("Job processing failed: %s", job.id)
          try:
            mark_job_status(active_connection, job.id, "failed", str(error))
          except psycopg.Error:
            LOGGER.exception("Could not mark job %s as failed", job.id)
    except psycopg.Error:
      LOGGER.exception("Database operation failed; retrying after poll interval")
      if connection is not None and not connection.closed:
        connection.rollback()
        connection.close()
      connection = None
    except Exception:  # pylint: disable=broad-exception-caught
      LOGGER.exception("Worker iteration failed; retrying after poll interval")

    time.sleep(poll_seconds)


if __name__ == "__main__":
  configure_logging()
  run_worker()
