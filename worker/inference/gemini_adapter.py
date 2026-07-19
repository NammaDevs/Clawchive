"""Gemini 2.5 Flash implementation of the media-description interface."""

import time
from pathlib import Path

from ._common import description_from_response, prompt_for, transcript_context
from .base import MediaDescription


class GeminiFlashAdapter:
  """Describes local media with Gemini Flash, retrying free-tier throttling."""

  _MAX_ATTEMPTS = 3
  _VIDEO_EXTENSIONS = {".avi", ".m4v", ".mkv", ".mov", ".mp4", ".webm"}

  def __init__(self, api_key: str) -> None:
    if not api_key:
      raise RuntimeError("GEMINI_API_KEY environment variable is required")
    self._api_key = api_key

  def describe(self, media_path: str) -> MediaDescription:
    """Uploads media to Gemini and returns its structured description."""
    try:
      from google import genai
    except ImportError as error:
      raise RuntimeError("google-genai must be installed for the Gemini adapter") from error

    transcript = transcript_context(media_path)
    client = genai.Client(api_key=self._api_key)
    last_error: Exception | None = None
    for attempt in range(self._MAX_ATTEMPTS):
      try:
        uploaded_file = client.files.upload(file=Path(media_path))
        if Path(media_path).suffix.lower() in self._VIDEO_EXTENSIONS:
          uploaded_file = self._wait_for_video(client, uploaded_file)
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[uploaded_file, prompt_for(transcript)],
            config={"response_mime_type": "application/json"},
        )
        response_text = getattr(response, "text", None)
        if not isinstance(response_text, str) or not response_text.strip():
          raise RuntimeError("Gemini returned an empty description")
        return description_from_response(response_text, transcript)
      except Exception as error:  # API errors vary by google-genai version.
        last_error = error
        if attempt == self._MAX_ATTEMPTS - 1:
          break
        time.sleep(2 ** attempt)
    raise RuntimeError("Gemini description failed after 3 attempts") from last_error

  def _wait_for_video(self, client: object, uploaded_file: object) -> object:
    """Waits for Gemini's Files API to finish processing a video upload."""
    for _ in range(60):
      state = getattr(uploaded_file, "state", None)
      state_name = getattr(state, "name", None)
      if state_name == "ACTIVE":
        return uploaded_file
      if state_name == "FAILED":
        raise RuntimeError("Gemini could not process the uploaded video")
      time.sleep(5)
      files = getattr(client, "files")
      uploaded_file = files.get(name=getattr(uploaded_file, "name"))
    raise RuntimeError("Gemini video processing timed out")
