"""Common types for pluggable media-description providers."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class MediaDescription:
  """Text metadata generated for a downloaded media item."""

  caption: str
  tags: list[str]
  transcript: str | None


class MediaDescriber(Protocol):
  """Describes a local media file for ingestion."""

  def describe(self, media_path: str) -> MediaDescription: ...
