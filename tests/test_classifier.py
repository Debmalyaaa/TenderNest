"""Classifier tests with a fake model."""
from app.schemas.classification import ClassificationResult
from app.services.classifier_service import classify_questions, keyword_category


def test_keyword_category() -> None:
    assert keyword_category("Provide your annual fee for support.") == "pricing"
    assert keyword_category("What is the RATE CARD?") == "pricing"
    assert keyword_category("Will you accept unlimited liability?") == "legal"
    assert keyword_category("Do you do a penetration test every year?") == "security"
    assert keyword_category("Will you commit to 99.99% uptime?") == "new_commitment"
    assert keyword_category("Describe your delivery methodology.") == ""
    # Whole words only: "coffee" contains "fee" but is not a fee.
    assert keyword_category("Is coffee provided?") == ""


def make_fake_batch(calls: list, forget: list[str] | None = None):
    """A fake model: everything is 'general' 0.9, except texts listed in `forget` (left out)."""
    forget = forget or []

    def fake_batch(batch_texts: list[str]) -> list[ClassificationResult]:
        calls.append(list(batch_texts))
        results = []
        for index, text in enumerate(batch_texts):
            if text not in forget:
                results.append(ClassificationResult(question_index=index, category="general", confidence=0.9))
        return results

    return fake_batch


def test_keyword_hits_skip_the_model_and_batches_hold_20() -> None:
    texts = [f"Tell us about topic {number}." for number in range(43)]
    texts.insert(5, "What is your price?")
    texts.insert(30, "Do you guarantee delivery?")
    assert len(texts) == 45

    calls: list = []
    results = classify_questions(texts, make_fake_batch(calls))

    assert len(results) == 45
    assert [len(batch) for batch in calls] == [20, 20, 3]  # 43 non-keyword questions
    assert results[5] == {"category": "pricing", "confidence": 1.0, "source": "keyword"}
    assert results[30]["category"] == "new_commitment"
    assert results[0] == {"category": "general", "confidence": 0.9, "source": "llm"}


def test_missing_result_is_asked_again_then_defaults() -> None:
    calls: list = []
    fake_batch = make_fake_batch(calls, forget=["Mystery question"])
    results = classify_questions(["Hello there", "Mystery question"], fake_batch)

    assert results[0]["source"] == "llm"
    assert results[1] == {"category": "general", "confidence": 0.0, "source": "default"}
    assert calls == [["Hello there", "Mystery question"], ["Mystery question"]]  # asked once more


def test_unknown_category_is_treated_as_missing() -> None:
    attempts = []

    def odd_batch(batch_texts: list[str]) -> list[ClassificationResult]:
        attempts.append(1)
        category = "banana" if len(attempts) == 1 else "legal"
        return [ClassificationResult(question_index=0, category=category, confidence=0.8)]

    results = classify_questions(["Something odd"], odd_batch)
    assert results[0] == {"category": "legal", "confidence": 0.8, "source": "llm"}


def test_no_questions() -> None:
    assert classify_questions([], make_fake_batch([])) == []


def test_batch_returning_none_is_reasked_then_defaults() -> None:
    calls = []

    def none_batch(batch_texts: list[str]):
        calls.append(1)
        return None

    results = classify_questions(["Something"], none_batch)
    assert results[0] == {"category": "general", "confidence": 0.0, "source": "default"}
    assert len(calls) == 2


def test_batch_that_raises_does_not_fail_everything() -> None:
    calls = []

    def flaky_batch(batch_texts: list[str]) -> list[ClassificationResult]:
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("provider error")
        return [ClassificationResult(question_index=0, category="general", confidence=0.9)]

    results = classify_questions(["Something"], flaky_batch)
    assert results[0]["source"] == "llm"  # the re-ask worked

    def always_broken(batch_texts: list[str]) -> list[ClassificationResult]:
        raise RuntimeError("down")

    assert classify_questions(["Something"], always_broken)[0]["source"] == "default"


def test_category_is_normalized() -> None:
    def shouting_batch(batch_texts: list[str]) -> list[ClassificationResult]:
        return [ClassificationResult(question_index=0, category=" Pricing ", confidence=0.9)]

    assert classify_questions(["Something"], shouting_batch)[0]["category"] == "pricing"
