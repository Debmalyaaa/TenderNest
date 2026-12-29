"""The only file that creates AI models. Everything else calls these functions."""
import logging
from functools import lru_cache
from threading import Lock

from langchain_core.embeddings import Embeddings

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.outputs import LLMResult
from langchain_community.cache import SQLiteCache
from langchain_core.globals import set_llm_cache
from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from app.config import LLM_CACHE_DB_PATH, get_settings
from app.database import SessionLocal
from app.models.ai_usage import AiUsage

logger = logging.getLogger(__name__)


class UsageLogger(BaseCallbackHandler):
    """Writes one ai_usage row after every chat model call. Never raises."""

    def __init__(self, model_name: str) -> None:
        self.model_name = model_name

    def on_llm_end(self, response: LLMResult, **kwargs) -> None:
        try:
            input_tokens = 0
            output_tokens = 0
            for generation_list in response.generations:
                for generation in generation_list:
                    message = getattr(generation, "message", None)
                    usage = getattr(message, "usage_metadata", None)
                    if not usage:
                        continue  # this provider did not report tokens: count 0
                    if "total_cost" in usage:
                        # LangChain adds this key only to answers replayed from the LLM cache.
                        # Those calls were free, so we do not count them.
                        return
                    input_tokens += usage.get("input_tokens", 0)
                    output_tokens += usage.get("output_tokens", 0)

            # Its own session: callbacks run on worker threads.
            db = SessionLocal()
            try:
                db.add(AiUsage(model=self.model_name, input_tokens=input_tokens, output_tokens=output_tokens))
                db.commit()
            finally:
                db.close()
        except Exception:
            # Tracking must never break an AI call.
            logger.exception("Could not save AI usage")


def get_chat_model(fast: bool = False) -> BaseChatModel:
    """Return the smart model, or the cheaper fast model when fast=True."""
    settings = get_settings()
    if settings.ai_key == "":
        raise RuntimeError("AI_KEY is not set in .env")
    if settings.base_url == "":
        raise RuntimeError("BASE_URL is not set in .env")
    if settings.ai_model == "":
        raise RuntimeError("AI_MODEL is not set in .env")

    if fast:
        model_name = settings.ai_model_fast
    else:
        model_name = settings.ai_model

    if "generativelanguage.googleapis.com" in settings.base_url:
        # Gemini (dev Mac only): its OpenAI-compatible endpoint drops the "thought
        # signature" Gemini requires on tool calls, which breaks the chat agent.
        # LangChain's own Gemini client keeps it. Every other provider uses ChatOpenAI.
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=model_name,
            google_api_key=settings.ai_key,
            temperature=0,
            max_retries=3,
            timeout=60,
            callbacks=[UsageLogger(model_name)],
        )

    return ChatOpenAI(
        model=model_name,
        base_url=settings.base_url,
        api_key=settings.ai_key,
        temperature=0,  # same question should give the same answer
        max_retries=3,
        timeout=60,
        callbacks=[UsageLogger(model_name)],
    )


class LocalMiniLM(Embeddings):
    """Use Chroma's CPU model without sending document vectors to a provider."""

    def __init__(self):
        from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
        self.model = DefaultEmbeddingFunction()
        self._lock = Lock()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        # Keep inference memory bounded on small hosts, even for parallel imports.
        with self._lock:
            return [self.model([text])[0].tolist() for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


@lru_cache(maxsize=1)
def _local_embeddings() -> LocalMiniLM:
    return LocalMiniLM()


def get_embeddings() -> Embeddings:
    """Return the embedding model that turns text into numbers for search."""
    settings = get_settings()
    if settings.embedding_model == "local/minilm":
        return _local_embeddings()
    if settings.embedding_key == "":
        raise RuntimeError("EMBEDDING_KEY (or AI_KEY) is not set in .env")
    if settings.embedding_base_url == "":
        raise RuntimeError("EMBEDDING_BASE_URL (or BASE_URL) is not set in .env")
    if settings.embedding_model == "":
        raise RuntimeError("EMBEDDING_MODEL is not set in .env")

    return OpenAIEmbeddings(
        model=settings.embedding_model,
        base_url=settings.embedding_base_url,
        api_key=settings.embedding_key,
        # Non-OpenAI providers reject the token arrays the SDK sends by default.
        check_embedding_ctx_length=False,
        # Some providers reject the SDK's default base64 format.
        model_kwargs={"encoding_format": "float"},
        chunk_size=settings.embedding_batch_size,
    )


def setup_llm_cache() -> None:
    """Call once at startup: the same prompt asked twice is answered for free."""
    if not get_settings().enable_llm_cache:
        return
    LLM_CACHE_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    set_llm_cache(SQLiteCache(database_path=str(LLM_CACHE_DB_PATH)))
