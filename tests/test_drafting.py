"""draft_answer with a fake chat model."""
from types import SimpleNamespace

from app.services import drafting_service
from app.services.drafting_service import INSUFFICIENT_MARKER, draft_answer

MATCHES = [{"answer_text": "We back up daily."}]


def draft_with_reply(content, monkeypatch) -> str:
    fake_model = SimpleNamespace(invoke=lambda messages: SimpleNamespace(content=content))
    monkeypatch.setattr(drafting_service, "get_chat_model", lambda fast=False: fake_model)
    return draft_answer("How often?", MATCHES, "HSBC")


def test_normal_reply(monkeypatch) -> None:
    assert draft_with_reply("  We back up daily.  ", monkeypatch) == "We back up daily."


def test_content_blocks_are_joined(monkeypatch) -> None:
    blocks = [{"type": "text", "text": "We back up "}, {"type": "text", "text": "daily."}]
    assert draft_with_reply(blocks, monkeypatch) == "We back up daily."


def test_empty_or_none_reply_is_insufficient(monkeypatch) -> None:
    assert draft_with_reply(None, monkeypatch) == INSUFFICIENT_MARKER
    assert draft_with_reply("   ", monkeypatch) == INSUFFICIENT_MARKER
    assert draft_with_reply([], monkeypatch) == INSUFFICIENT_MARKER


def test_insufficient_with_explanation(monkeypatch) -> None:
    assert draft_with_reply("insufficient: the content is about backups.", monkeypatch) == INSUFFICIENT_MARKER


def test_no_matches_skips_the_model() -> None:
    assert draft_answer("How often?", [], "HSBC") == INSUFFICIENT_MARKER
