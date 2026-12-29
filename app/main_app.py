"""Builds the FastAPI app."""
import os
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import CHROMA_DIR, DATA_DIR, EXPORTS_DIR, UPLOADS_DIR, get_settings
from app.database import create_tables
from app.routers import chat, export, health, knowledge_base, questions, rfps, sources, usage
from app.services.ai_client import get_embeddings, setup_llm_cache
from app.services.kb_import_service import mark_stuck_kb_documents_as_failed
from app.services.pipeline_service import mark_stuck_rfps_as_failed


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Runs once at startup: make sure folders and tables exist.
    for folder in [DATA_DIR, UPLOADS_DIR, EXPORTS_DIR, CHROMA_DIR]:
        folder.mkdir(parents=True, exist_ok=True)
    create_tables()
    setup_llm_cache()
    mark_stuck_rfps_as_failed()
    mark_stuck_kb_documents_as_failed()
    # Verify the local model once before Render sends traffic to a new instance.
    if os.getenv("RENDER") == "true" and get_settings().embedding_model == "local/minilm":
        vector = get_embeddings().embed_query("TenderNest startup check")
        if len(vector) != 384 or not any(vector):
            raise RuntimeError("MiniLM failed its startup check")
    yield


app = FastAPI(title="TenderNest API", lifespan=lifespan)

# Allow local dev and any deployed frontend origins configured via env vars.
_settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=_settings.cors_origins,
    allow_origin_regex=_settings.cors_origin_regex,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(knowledge_base.router)
app.include_router(rfps.router)
app.include_router(questions.router)
app.include_router(sources.router)
app.include_router(export.router)
app.include_router(chat.router)
app.include_router(usage.router)
