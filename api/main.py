"""FastAPI application entry point."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from db import create_pool
from routers.ingest import router as ingest_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
  """Creates and closes resources shared by API requests."""
  app.state.db_pool = await create_pool()
  try:
    yield
  finally:
    await app.state.db_pool.close()


app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(ingest_router)


@app.get("/health")
async def health_check() -> dict[str, str]:
  """Reports whether the API process is running."""
  return {"status": "ok"}
