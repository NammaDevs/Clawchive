"""Local Ollama implementation of the media-description interface."""

import logging
import subprocess
from pathlib import Path

from ._common import transcript_context
from .base import MediaDescription

LOGGER = logging.getLogger(__name__)


def _plain_prompt_for(transcript: str | None) -> str:
  """Returns a simple captioning prompt that small vision models can follow.

  Unlike ``prompt_for`` in _common.py, this does NOT ask the model to return
  JSON - moondream and similar small models silently refuse or produce an empty
  response when given a strict schema constraint.
  """
  base = "Describe the image. Response must be in English."
  if transcript:
    return f"{base} Use this subtitle text as context:\n{transcript}"
  return base


class OllamaAdapter:
  """Describes images or video frames with a locally running Ollama model."""

  def __init__(self, model: str, base_url: str) -> None:
    if not model:
      raise RuntimeError("OLLAMA_MODEL environment variable is required")
    self._model = model
    self._base_url = base_url.rstrip("/")

  def describe(self, media_path: str) -> MediaDescription:
    """Sends the media image or a video frame to Ollama's generate endpoint."""
    try:
      import ollama
    except ImportError as error:
      raise RuntimeError("ollama must be installed for the Ollama adapter") from error

    transcript = transcript_context(media_path)
    image_path, temporary_frame = self._caption_image(Path(media_path))
    try:
      client = ollama.Client(host=self._base_url)
      response = client.generate(
          model=self._model,
          prompt=_plain_prompt_for(transcript),
          images=[str(image_path)],
      )
      response_text = response.get("response")
      if not isinstance(response_text, str) or not response_text.strip():
        raise RuntimeError("Ollama returned an empty description")

      LOGGER.debug("ollama_raw_response: %s", response_text[:500])
      return MediaDescription(
          caption=response_text.strip(),
          tags=[],
          transcript=transcript,
      )
    except Exception as error:
      raise RuntimeError(f"Ollama generation failed at {self._base_url}: {error}") from error
    finally:
      if temporary_frame:
        image_path.unlink(missing_ok=True)

  def _caption_image(self, media_path: Path) -> tuple[Path, bool]:
    """Returns an image local vision models can caption, extracting a frame if needed."""
    if media_path.suffix.lower() in {".avif", ".gif", ".jpeg", ".jpg", ".png", ".webp"}:
      return media_path, False
    frame_path = media_path.with_suffix(".ollama-frame.jpg")
    try:
      subprocess.run(
          ["ffmpeg", "-y", "-i", str(media_path), "-frames:v", "1", str(frame_path)],
          check=True, capture_output=True, text=True,
      )
    except (FileNotFoundError, subprocess.CalledProcessError) as error:
      raise RuntimeError("ffmpeg is required to caption non-image media with Ollama") from error
    return frame_path, True
