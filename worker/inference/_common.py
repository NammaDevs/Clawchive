"""Shared helpers for inference adapters."""

import json
from pathlib import Path

from .base import MediaDescription


def transcript_context(media_path: str) -> str | None:
  """Returns subtitle text found next to a downloaded media file, if any."""
  media = Path(media_path)
  subtitles = sorted(media.parent.glob("*.vtt"))
  if not subtitles:
    return None

  lines: list[str] = []
  for raw_line in subtitles[0].read_text(encoding="utf-8", errors="replace").splitlines():
    line = raw_line.strip()
    if (not line or line == "WEBVTT" or "-->" in line or line.isdigit()
        or line.startswith(("NOTE", "Kind:", "Language:"))):
      continue
    if not lines or lines[-1] != line:
      lines.append(line)
  return "\n".join(lines) or None


def description_from_response(response_text: str, transcript: str | None) -> MediaDescription:
  """Parses the providers' JSON response, tolerating a plain-text fallback."""
  try:
    payload = json.loads(response_text)
  except json.JSONDecodeError:
    return MediaDescription(caption=response_text.strip(), tags=[], transcript=transcript)

  caption = payload.get("caption", "")
  tags = payload.get("tags", [])
  returned_transcript = payload.get("transcript")
  return MediaDescription(
      caption=caption if isinstance(caption, str) else str(caption),
      tags=[tag for tag in tags if isinstance(tag, str)] if isinstance(tags, list) else [],
      transcript=(transcript if transcript is not None
                  else returned_transcript if isinstance(returned_transcript, str)
                  else None),
  )


def prompt_for(transcript: str | None) -> str:
  """Builds a compact, structured captioning prompt."""
  prompt = (
      "Return JSON only with keys caption (string), tags (array of short strings), "
      "and transcript (string or null). Provide a concise, factual English description."
  )
  if transcript:
    return f"{prompt}\nUse this existing English subtitle transcript as context:\n{transcript}"
  return f"{prompt}\nDescribe the supplied image or video directly."
