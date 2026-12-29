from fastapi.testclient import TestClient
from langchain_core.caches import InMemoryCache
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from app.main_app import app
from app.models.ai_usage import AiUsage
from app.services.ai_client import UsageLogger
from app.services.usage_service import get_usage_summary


def add_usage(db_session, model: str, input_tokens: int, output_tokens: int) -> None:
    db_session.add(AiUsage(model=model, input_tokens=input_tokens, output_tokens=output_tokens))
    db_session.commit()


def test_summary_adds_up_and_prices_known_models(db_session) -> None:
    add_usage(db_session, "claude-haiku-5-5", 1_000_000, 1_000_000)
    add_usage(db_session, "claude-haiku-5-5", 0, 0)
    add_usage(db_session, "gemini-2.5-flash", 500, 100)

    summary = get_usage_summary(db_session)

    assert summary["calls"] == 3
    assert summary["input_tokens"] == 1_000_500
    assert summary["estimated_cost_usd"] == 6.0  # 1 + 5 dollars for Haiku, 0 for Gemini
    assert len(summary["models"]) == 2


def test_summary_cost_is_null_when_a_model_is_unknown(db_session) -> None:
    add_usage(db_session, "claude-haiku-5-5", 10, 10)
    add_usage(db_session, "mystery-model", 10, 10)

    summary = get_usage_summary(db_session)

    assert summary["estimated_cost_usd"] is None


def test_usage_endpoint_with_no_calls(db_session) -> None:
    response = TestClient(app).get("/usage")

    assert response.status_code == 200
    assert response.json()["calls"] == 0
    assert response.json()["estimated_cost_usd"] == 0


def make_fake_model(cache=None) -> GenericFakeChatModel:
    reply = AIMessage(content="hi", usage_metadata={"input_tokens": 7, "output_tokens": 3, "total_tokens": 10})
    return GenericFakeChatModel(
        messages=iter([reply, reply]), callbacks=[UsageLogger("claude-haiku-5-5")], cache=cache
    )


def test_logger_saves_tokens_after_a_call(db_session) -> None:
    make_fake_model().invoke("hello")

    row = db_session.query(AiUsage).one()
    assert (row.model, row.input_tokens, row.output_tokens) == ("claude-haiku-5-5", 7, 3)


def test_logger_does_not_count_cached_answers(db_session) -> None:
    model = make_fake_model(cache=InMemoryCache())
    model.invoke("same prompt")
    model.invoke("same prompt")

    assert db_session.query(AiUsage).count() == 1


def test_logger_saves_zero_when_provider_reports_nothing(db_session) -> None:
    model = GenericFakeChatModel(messages=iter([AIMessage(content="hi")]), callbacks=[UsageLogger("m")])
    model.invoke("hello")

    row = db_session.query(AiUsage).one()
    assert (row.input_tokens, row.output_tokens) == (0, 0)
