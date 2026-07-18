"""Pydantic models used by the API request handlers."""

from typing import Literal

from pydantic import BaseModel, HttpUrl


class LinkIngestRequest(BaseModel):
  """A media link submitted for asynchronous ingestion."""

  url: HttpUrl
  platform: Literal["whatsapp", "instagram", "manual"]


class JobQueuedResponse(BaseModel):
  """Response returned after an ingestion job is queued."""

  job_id: str
  status: Literal["pending"]


class TelegramWebhookResponse(BaseModel):
  """Response returned after a Telegram update is handled."""

  job_id: str | None = None
  status: Literal["pending"] | None = None
