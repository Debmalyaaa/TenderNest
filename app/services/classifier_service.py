"""Tags every question with a category: cheap keyword rules first, the AI model for the rest."""
import logging
import re
from typing import Callable

from langchain_core.messages import HumanMessage, SystemMessage

from app.models.constants import SENSITIVE_CATEGORIES
from app.prompts import CLASSIFICATION_PROMPT
from app.schemas.classification import ClassificationResult, ClassificationList
from app.services.ai_client import get_chat_model

CATEGORIES = ["general"] + SENSITIVE_CATEGORIES
BATCH_SIZE = 20

logger = logging.getLogger(__name__)

SOURCE_KEYWORD = "keyword"
SOURCE_LLM = "llm"
SOURCE_DEFAULT = "default"

# Only the obvious words live here. The AI model handles everything else.
CATEGORY_KEYWORDS = {
    "pricing": ["price", "pricing", "cost", "fee", "fees", "rate card", "commercial"],
    "legal": [
        "liability", "indemnity", "indemnification", "contract terms",
        "termination", "warranty", "governing law", "intellectual property",
    ],
    "security": [
        "encryption", "penetration test", "data residency", "access control",
        "vulnerability", "cyber", "soc 2", "iso 27001",
    ],
    "new_commitment": ["will you commit", "guarantee", "99.99"],
}


def keyword_category(text: str) -> str:
    """Return the category when a keyword is found, or "" when none is."""
    lowered_text = text.lower()
    for category, keywords in CATEGORY_KEYWORDS.items():
        for keyword in keywords:
            # \b = word boundary, so "fee" does not match inside "coffee".
            pattern = r"\b" + re.escape(keyword) + r"\b"
            if re.search(pattern, lowered_text):
                return category
    return ""


def classify_batch_with_llm(batch_texts: list[str]) -> list[ClassificationResult]:
    """One model call for up to 20 questions. Questions are numbered 0, 1, 2..."""
    model = get_chat_model().with_structured_output(ClassificationList, method="function_calling")
    numbered_lines = []
    for index, text in enumerate(batch_texts):
        numbered_lines.append(f"{index}. {text}")
    user_text = "Questions:\n" + "\n".join(numbered_lines)
    result = model.invoke([SystemMessage(content=CLASSIFICATION_PROMPT), HumanMessage(content=user_text)])
    if result is None:  # some providers return nothing when function calling fails
        return []
    return result.results


def ask_in_batches(
    texts: list[str],
    classify_batch: Callable[[list[str]], list[ClassificationResult]],
) -> list[dict]:
    """Classify texts batch by batch. Entries are {} when the model gave no usable answer."""
    answers: list[dict] = [{} for _ in texts]
    for start in range(0, len(texts), BATCH_SIZE):
        batch_texts = texts[start : start + BATCH_SIZE]
        try:
            batch_results = classify_batch(batch_texts)
        except Exception:
            # One failed batch must not fail the whole RFP: its questions are re-asked, then sent to a person.
            logger.exception("Classifying a batch of %s questions failed", len(batch_texts))
            continue
        for result in batch_results or []:
            index_in_batch = result.question_index
            if index_in_batch < 0 or index_in_batch >= len(batch_texts):
                continue  # the model invented a number
            category = result.category.strip().lower()
            if category not in CATEGORIES:
                continue  # unknown category: treat as missing and ask again
            confidence = min(1.0, max(0.0, result.confidence))
            answers[start + index_in_batch] = {"category": category, "confidence": confidence}
    return answers


def classify_questions(
    question_texts: list[str],
    classify_batch: Callable[[list[str]], list[ClassificationResult]] | None = None,
) -> list[dict]:
    """Return one {"category", "confidence", "source"} per question, in the same order.

    Tests pass a fake classify_batch so no AI model is called.
    """
    if classify_batch is None:
        classify_batch = classify_batch_with_llm

    results: list[dict] = [{} for _ in question_texts]
    positions_for_llm: list[int] = []

    for position, text in enumerate(question_texts):
        category = keyword_category(text)
        if category != "":
            results[position] = {"category": category, "confidence": 1.0, "source": SOURCE_KEYWORD}
        else:
            positions_for_llm.append(position)

    # First try, then one more try for the questions the model skipped.
    for _attempt in range(2):
        if len(positions_for_llm) == 0:
            break
        texts = [question_texts[position] for position in positions_for_llm]
        answers = ask_in_batches(texts, classify_batch)
        still_missing: list[int] = []
        for position, answer in zip(positions_for_llm, answers):
            if answer == {}:
                still_missing.append(position)
            else:
                results[position] = {**answer, "source": SOURCE_LLM}
        positions_for_llm = still_missing

    # Still no answer: confidence 0.0 sends the question to a human.
    for position in positions_for_llm:
        results[position] = {"category": "general", "confidence": 0.0, "source": SOURCE_DEFAULT}
    return results
