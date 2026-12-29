import pytest

from app.config import Settings
from app.services import ai_client


def make_empty_settings() -> Settings:
    return Settings(
        ai_key="", base_url="", ai_model="", ai_model_fast="", embedding_model="",
        embedding_base_url="", embedding_key="", database_url="", ai_max_concurrency=3,
        embedding_batch_size=20, enable_llm_cache=True, classifier_confidence_threshold=0.7,
        min_match_score=0.6, reuse_match_score=0.9,
    )


def test_chat_model_without_key_raises_clear_error(monkeypatch) -> None:
    monkeypatch.setattr(ai_client, "get_settings", make_empty_settings)
    with pytest.raises(RuntimeError, match="AI_KEY is not set in .env"):
        ai_client.get_chat_model()


def test_embeddings_without_model_raises_clear_error(monkeypatch) -> None:
    settings = make_empty_settings()
    settings.embedding_key = "key"
    settings.embedding_base_url = "http://example.com"
    monkeypatch.setattr(ai_client, "get_settings", lambda: settings)
    with pytest.raises(RuntimeError, match="EMBEDDING_MODEL is not set in .env"):
        ai_client.get_embeddings()


def test_embeddings_use_required_provider_options(monkeypatch) -> None:
    settings = make_empty_settings()
    settings.embedding_key = "key"
    settings.embedding_base_url = "http://example.com"
    settings.embedding_model = "some-model"
    monkeypatch.setattr(ai_client, "get_settings", lambda: settings)
    embeddings = ai_client.get_embeddings()
    assert embeddings.check_embedding_ctx_length is False
    assert embeddings.model_kwargs == {"encoding_format": "float"}
    assert embeddings.chunk_size == 20


def test_setup_llm_cache_does_not_crash_without_keys(monkeypatch) -> None:
    settings = make_empty_settings()
    settings.enable_llm_cache = False
    monkeypatch.setattr(ai_client, "get_settings", lambda: settings)
    ai_client.setup_llm_cache()


def test_default_embeddings_do_not_require_provider_credentials(monkeypatch):
    from app.config import get_settings

    for key in ("AI_KEY", "BASE_URL", "EMBEDDING_KEY", "EMBEDDING_BASE_URL"):
        monkeypatch.setenv(key, "")
    for value in ("", "  ", "local/minilm"):
        monkeypatch.setenv("EMBEDDING_MODEL", value)
        settings = get_settings()
        assert settings.embedding_model == "local/minilm"
        assert settings.embeddings_configured
    monkeypatch.setenv("EMBEDDING_MODEL", "remote-model")
    settings = get_settings()
    assert settings.embedding_model == "remote-model"
    assert not settings.embeddings_configured
