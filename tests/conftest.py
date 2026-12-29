"""Test setup: every test run uses a throwaway SQLite file, never data/app.db."""
import os
import tempfile

# This must happen BEFORE app.database is imported, because the engine is
# created at import time from DATABASE_URL. Real env vars beat .env.
temp_folder = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{temp_folder}/test.db"

# Tests must behave the same on every machine and never call a real AI service,
# whatever the developer's .env says. Empty means "not set"; real env vars beat .env.
for name in ["AI_KEY", "BASE_URL", "AI_MODEL", "AI_MODEL_FAST", "EMBEDDING_MODEL", "EMBEDDING_BASE_URL", "EMBEDDING_KEY"]:
    os.environ[name] = ""
os.environ["CLASSIFIER_CONFIDENCE_THRESHOLD"] = "0.7"
os.environ["MIN_MATCH_SCORE"] = "0.60"
os.environ["REUSE_MATCH_SCORE"] = "0.90"
os.environ["ENABLE_LLM_CACHE"] = "false"

import pytest  # noqa: E402

from app.database import Base, SessionLocal, engine, create_tables  # noqa: E402


@pytest.fixture
def db_session():
    """A fresh, empty database for each test."""
    create_tables()
    session = SessionLocal()
    yield session
    session.close()
    Base.metadata.drop_all(bind=engine)


# ---- shared fixtures for Phase 3 (no keys, no network) ----
from langchain_core.embeddings import DeterministicFakeEmbedding  # noqa: E402

from app.graphs.checkpointer import get_checkpointer  # noqa: E402
from app.graphs.question_graph import build_question_graph  # noqa: E402
from app.services.knowledge_base_service import get_vector_store  # noqa: E402
from tests.kb_fixture import get_fixture_known_clients, load_fixture_documents  # noqa: E402


@pytest.fixture
def fake_embeddings() -> DeterministicFakeEmbedding:
    # Only exact-text matches score high with fake embeddings.
    return DeterministicFakeEmbedding(size=64)


@pytest.fixture
def loaded_store(fake_embeddings, tmp_path):
    vector_store = get_vector_store(embeddings=fake_embeddings, persist_directory=tmp_path / "chroma")
    load_fixture_documents(vector_store)
    return vector_store


@pytest.fixture
def checkpoints_path(tmp_path):
    return tmp_path / "checkpoints.db"


@pytest.fixture
def question_graph_for_tests(checkpoints_path):
    return build_question_graph(get_checkpointer(checkpoints_path))


@pytest.fixture(autouse=True)
def no_learning_loop(monkeypatch):
    """Tests never touch the real knowledge base or embeddings. Learning-loop tests override this."""
    from app.services import export_service

    monkeypatch.setattr(export_service, "add_approved_answer", lambda *args, **kwargs: False)


@pytest.fixture(autouse=True)
def fixture_known_clients(monkeypatch):
    """The app reads known clients from the database; tests use the clients of the JSON fixtures instead."""
    from app.graphs import question_graph
    from app.services import chat_service, export_service, knowledge_base_service, review_service

    for module in [knowledge_base_service, question_graph, chat_service, export_service, review_service]:
        monkeypatch.setattr(module, "get_known_clients", get_fixture_known_clients)
