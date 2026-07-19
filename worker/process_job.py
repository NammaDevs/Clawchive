"""Download media for queued ingestion jobs and persist its metadata."""

import json
import logging
import os
import shutil
import subprocess
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
import sys

from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import DictRow

from .inference import get_adapter


LOGGER = logging.getLogger(__name__)
TMP_ROOT = Path(__file__).resolve().parent / "tmp"
IMAGE_EXTENSIONS = {".avif", ".gif", ".jpeg", ".jpg", ".png", ".webp"}
VIDEO_EXTENSIONS = {".avi", ".m4v", ".mkv", ".mov", ".mp4", ".webm"}


@dataclass(frozen=True)
class DownloadedMedia:
  """The downloaded primary media file and optional subtitle transcript."""

  path: Path
  media_type: str
  source_platform: str
  source_url: str
  transcript: str | None = None


def _log_event(event: str, **fields: object) -> None:
  """Emits a structured downloader event without exposing credentials."""
  LOGGER.info(json.dumps({"event": event, **fields}, default=str))


def _media_files(directory: Path) -> list[Path]:
  """Returns downloaded media files, excluding subtitle and tool sidecar files."""
  ignored_extensions = {".description", ".json", ".part", ".srt", ".vtt"}
  return sorted(
      path for path in directory.rglob("*")
      if path.is_file() and path.suffix.lower() not in ignored_extensions
  )


def _media_type(path: Path) -> str:
  """Infers the database media type from a downloaded filename."""
  if path.suffix.lower() in IMAGE_EXTENSIONS:
    return "image"
  if path.suffix.lower() in {".aac", ".flac", ".m4a", ".mp3", ".ogg", ".wav"}:
    return "audio"
  return "video"


def _transcript_from_vtt(path: Path) -> str | None:
  """Extracts readable subtitle text from a WebVTT file."""
  lines: list[str] = []
  for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
    line = raw_line.strip()
    if not line or line == "WEBVTT" or "-->" in line or line.isdigit():
      continue
    if line.startswith(("NOTE", "Kind:", "Language:")):
      continue
    if not lines or lines[-1] != line:
      lines.append(line)
  transcript = "\n".join(lines).strip()
  return transcript or None


def _run(command: list[str], job_id: str) -> None:
  """Runs a downloader command and raises a useful error on failure."""
  downloader = (
      command[2]
      if len(command) > 2 and command[0] == sys.executable and command[1] == "-m"
      else command[0]
  )
  try:
    subprocess.run(command, check=True, capture_output=True, text=True)
  except FileNotFoundError as error:
    raise RuntimeError(f"Required downloader is unavailable: {downloader}") from error
  except subprocess.CalledProcessError as error:
    output = (error.stderr or error.stdout or "").strip()
    _log_event("media_download_failed", job_id=job_id, downloader=downloader)
    raise RuntimeError(f"{downloader} failed: {output[-1000:]}") from error



def _download_telegram(payload: dict[str, Any], destination: Path) -> DownloadedMedia:
  """Resolves and downloads a Telegram Bot API file into ``destination``."""
  file_id = payload.get("file_id")
  if not isinstance(file_id, str) or not file_id:
    raise ValueError("Telegram job payload requires a file_id")
  token = os.environ.get("TELEGRAM_BOT_TOKEN")
  if not token:
    raise RuntimeError("TELEGRAM_BOT_TOKEN environment variable is required")

  api_base = f"https://api.telegram.org/bot{token}"
  query = urllib.parse.urlencode({"file_id": file_id})
  with urllib.request.urlopen(f"{api_base}/getFile?{query}", timeout=30) as response:
    response_data = json.load(response)
  file_path = response_data.get("result", {}).get("file_path")
  if not response_data.get("ok") or not isinstance(file_path, str):
    raise RuntimeError("Telegram getFile did not return a file path")

  output_path = destination / Path(file_path).name
  download_url = f"https://api.telegram.org/file/bot{token}/{file_path}"
  with urllib.request.urlopen(download_url, timeout=120) as response:
    with output_path.open("wb") as output:
      shutil.copyfileobj(response, output)
  return DownloadedMedia(
      path=output_path,
      media_type=_media_type(output_path),
      source_platform="telegram",
      source_url=f"telegram://file/{file_id}",
  )


def _is_image_post(payload: dict[str, Any], url: str) -> bool:
  """Returns whether a URL should be handled by gallery-dl."""
  if payload.get("media_type") == "image":
    return True
  parsed = urllib.parse.urlparse(url)
  if Path(parsed.path).suffix.lower() in IMAGE_EXTENSIONS:
    return True
  host = parsed.netloc.lower().removeprefix("www.")
  return host.endswith("instagram.com") and "/p/" in parsed.path


def _download_url(payload: dict[str, Any], destination: Path, job_id: str) -> DownloadedMedia:
  """Downloads a link with yt-dlp or gallery-dl based on its media kind."""
  url = payload.get("url")
  if not isinstance(url, str) or not url:
    raise ValueError("URL job payload requires a url")
  platform = payload.get("platform")
  source_platform = platform if isinstance(platform, str) and platform else "manual"

  if _is_image_post(payload, url):
    _run([sys.executable, "-m", "gallery_dl", "-D", str(destination), url], job_id)
  else:
    _run([
        sys.executable,
        "-m",
        "yt_dlp",
        "--write-subs",
        "--write-auto-subs",
        "--sub-lang",
        "en",
        "-o",
        str(destination / "%(title).200B-%(id)s.%(ext)s"),
        url,
    ], job_id)


  files = _media_files(destination)
  if not files:
    raise RuntimeError("Downloader completed without producing a media file")
  subtitle_files = sorted(destination.rglob("*.vtt"))
  transcript = _transcript_from_vtt(subtitle_files[0]) if subtitle_files else None
  if transcript:
    _log_event("subtitle_transcript_extracted", job_id=job_id, transcript=transcript)
  return DownloadedMedia(
      path=files[0],
      media_type=_media_type(files[0]),
      source_platform=source_platform,
      source_url=url,
      transcript=transcript,
  )


def _insert_media(
    connection: psycopg.Connection[DictRow], job_id: str, media: DownloadedMedia
) -> str:
  """Creates a media row and attaches it to the job in one transaction."""
  media_id = str(uuid.uuid4())
  with connection.transaction():
    connection.execute(
        """
        INSERT INTO media (
          id, local_path, media_type, source_platform, source_url, transcript
        ) VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (media_id, str(media.path), media.media_type, media.source_platform,
         media.source_url, media.transcript),
    )
    connection.execute(
        "UPDATE jobs SET media_id = %s, updated_at = NOW() WHERE id = %s",
        (media_id, job_id),
    )
  _log_event("media_persisted", job_id=job_id, media_id=media_id,
             local_path=str(media.path), media_type=media.media_type)
  return media_id


def _update_media_description(
    connection: psycopg.Connection[DictRow], media_id: str, media_path: Path
) -> None:
  """Generates and stores caption/transcript metadata for a media row."""
  description = get_adapter().describe(str(media_path))
  connection.execute(
      "UPDATE media SET caption = %s, transcript = %s WHERE id = %s",
      (description.caption, description.transcript, media_id),
  )
  connection.commit()
  _log_event("media_described", media_id=media_id, local_path=str(media_path))


def process_job(
    connection: psycopg.Connection[DictRow], job_id: str, payload: dict[str, Any]
) -> str:
  """Downloads a job's media, records it, and always removes job temp files."""
  destination = TMP_ROOT / job_id
  destination.mkdir(parents=True, exist_ok=False)
  try:
    if payload.get("platform") == "telegram":
      media = _download_telegram(payload, destination)
    else:
      media = _download_url(payload, destination, job_id)
    media_id = _insert_media(connection, job_id, media)
    _update_media_description(connection, media_id, media.path)
    return media_id
  finally:
    shutil.rmtree(destination, ignore_errors=True)
    _log_event("job_temp_cleaned", job_id=job_id)
