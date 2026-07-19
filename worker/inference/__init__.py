"""Pluggable inference adapter factory."""

from .base import MediaDescriber
from .gemini_adapter import GeminiFlashAdapter
from .ollama_adapter import OllamaAdapter
from ..settings import settings


def get_adapter() -> MediaDescriber:
  """Returns the inference adapter selected by INFERENCE_ADAPTER."""
  adapter_name = settings.inference_adapter.lower().replace("-", "_")
  if adapter_name in {"", "gemini", "gemini_flash"}:
    return GeminiFlashAdapter(settings.gemini_api_key or "")
  if adapter_name in {"ollama", "local_ollama"}:
    return OllamaAdapter(settings.ollama_model, settings.ollama_base_url)
  raise ValueError(f"Unsupported INFERENCE_ADAPTER: {settings.inference_adapter}")


__all__ = ["MediaDescriber", "GeminiFlashAdapter", "OllamaAdapter", "get_adapter"]
