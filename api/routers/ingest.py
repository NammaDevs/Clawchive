"""Endpoints that queue media ingestion jobs for the worker."""

import json
from typing import Any
from uuid import uuid4

import asyncpg
from fastapi import APIRouter, Depends, Header, HTTPException

from config import settings
from db import get_db
from schemas import (
    JobQueuedResponse,
    LinkIngestRequest,
    TelegramWebhookResponse,
)


router = APIRouter()


def _get_telegram_message(update: dict[str, Any]) -> dict[str, Any] | None:
  """Returns the Telegram message object carried by an update, if any."""
  for field in (
      "message",
      "edited_message",
      "channel_post",
      "edited_channel_post",
  ):
    message = update.get(field)
    if isinstance(message, dict):
      return message
  return None


def _get_telegram_file_id(message: dict[str, Any]) -> str | None:
  """Returns a supported media file ID from a Telegram message."""
  for field in ("video", "document"):
    media = message.get(field)
    if isinstance(media, dict) and isinstance(media.get("file_id"), str):
      return media["file_id"]

  photos = message.get("photo")
  if isinstance(photos, list):
    for photo in reversed(photos):
      if isinstance(photo, dict) and isinstance(photo.get("file_id"), str):
        return photo["file_id"]
  return None


async def _queue_job(
    connection: asyncpg.Connection, payload: dict[str, str]
) -> str:
  """Inserts a pending worker job and returns its ID."""
  job_id = str(uuid4())
  # No blocking I/O occurs here beyond this single INSERT; the worker does all slow work.
  await connection.execute(
      "INSERT INTO jobs (id, status, payload) VALUES ($1, 'pending', $2::jsonb)",
      job_id,
      json.dumps(payload),
  )
  return job_id


@router.post("/webhooks/telegram", response_model=TelegramWebhookResponse)
async def telegram_webhook(
    update: dict[str, Any],
    x_telegram_bot_api_secret_token: str | None = Header(default=None),
    connection: asyncpg.Connection = Depends(get_db),
) -> TelegramWebhookResponse:
  """Queues supported Telegram media updates after secret-token validation."""
  if x_telegram_bot_api_secret_token != settings.telegram_bot_token:
    raise HTTPException(status_code=401, detail="Invalid Telegram webhook secret")

  message = _get_telegram_message(update)
  if message is None:
    return TelegramWebhookResponse()

  file_id = _get_telegram_file_id(message)
  if file_id is None:
    return TelegramWebhookResponse()

  caption = message.get("caption") or message.get("text") or ""
  if not isinstance(caption, str):
    caption = ""
  job_id = await _queue_job(
      connection,
      {"platform": "telegram", "file_id": file_id, "caption": caption},
  )
  return TelegramWebhookResponse(job_id=job_id, status="pending")


@router.post("/ingest/link", response_model=JobQueuedResponse, status_code=201)
async def ingest_link(
    request: LinkIngestRequest,
    connection: asyncpg.Connection = Depends(get_db),
) -> JobQueuedResponse:
  """Queues a fallback URL ingestion job for the worker."""
  job_id = await _queue_job(
      connection,
      {"platform": request.platform, "url": str(request.url)},
  )
  return JobQueuedResponse(job_id=job_id, status="pending")
