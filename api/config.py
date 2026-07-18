"""Application configuration loaded from environment variables."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


_ENV_EXAMPLE_PATH = Path(__file__).resolve().parent.parent / ".env.example"


class Settings(BaseSettings):
  """Runtime settings for the API and its external integrations."""

  database_url: str
  frontend_origin: str
  gemini_api_key: str
  moondream_api_key: str
  inference_adapter: str
  telegram_bot_token: str

  model_config = SettingsConfigDict(
      env_file=_ENV_EXAMPLE_PATH,
      env_file_encoding="utf-8",
      extra="ignore",
  )


# Settings values are provided by the environment file or process environment.
# Pylance cannot infer BaseSettings' runtime source for these required fields.
settings = Settings()  # pyright: ignore[reportCallIssue]
