"""Worker settings loaded from the environment and the project .env file."""

import os
from dataclasses import dataclass
from pathlib import Path


def _env_file_values() -> dict[str, str]:
  """Reads simple KEY=VALUE entries without adding a dotenv dependency."""
  env_path = Path(__file__).resolve().parent.parent / ".env"
  if not env_path.exists():
    return {}

  values: dict[str, str] = {}
  for raw_line in env_path.read_text(encoding="utf-8").splitlines():
    line = raw_line.strip()
    if not line or line.startswith("#") or "=" not in line:
      continue
    key, value = line.split("=", maxsplit=1)
    values[key.strip()] = value.strip().strip('"').strip("'")
  return values


@dataclass(frozen=True)
class Settings:
  """Inference configuration for the long-running worker."""

  inference_adapter: str
  gemini_api_key: str | None
  ollama_base_url: str
  ollama_model: str

  @classmethod
  def from_environment(cls) -> "Settings":
    """Builds settings, letting explicit process values override .env."""
    file_values = _env_file_values()

    def value(name: str, default: str | None = None) -> str | None:
      return os.environ.get(name, file_values.get(name, default))

    return cls(
        inference_adapter=(value("INFERENCE_ADAPTER", "gemini") or "gemini"),
        gemini_api_key=value("GEMINI_API_KEY"),
        ollama_base_url=(value("OLLAMA_BASE_URL", "http://localhost:11434")
                         or "http://localhost:11434"),
        ollama_model=value("OLLAMA_MODEL", "llava") or "llava",
    )


settings = Settings.from_environment()
