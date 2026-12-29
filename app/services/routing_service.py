"""Decides what happens to a question: human review, reuse an approved answer, or draft one."""
from app.models.constants import SENSITIVE_CATEGORIES

ROUTE_REVIEW = "review"
ROUTE_REUSE = "reuse"
ROUTE_DRAFT = "draft"


def get_usable_matches(matches: list[dict]) -> list[dict]:
    """Matches that are safe to use (not another client's client-specific answer)."""
    usable_matches = []
    for match in matches:
        if match["usable"]:
            usable_matches.append(match)
    return usable_matches


def find_best_match(matches: list[dict]) -> dict | None:
    """The match with the highest score, or None when the list is empty."""
    best_match = None
    for match in matches:
        if best_match is None or match["score"] > best_match["score"]:
            best_match = match
    return best_match


def decide_route(
    category: str,
    confidence: float,
    matches: list[dict],
    confidence_threshold: float,
    min_match_score: float,
    reuse_match_score: float,
    best_match_mentions_other_client: bool,
) -> tuple[str, str]:
    """Return (route, reason). The first rule that fits wins, so the order matters."""
    # Rule 1: sensitive topics always go to a person.
    if category in SENSITIVE_CATEGORIES:
        return ROUTE_REVIEW, "Sensitive topic: a person decides"

    # Rule 2: we are not sure what kind of question this is.
    if confidence < confidence_threshold:
        return ROUTE_REVIEW, "Unsure how to classify this question"

    # Rule 3: nothing in the library answers it well enough.
    best_match = find_best_match(get_usable_matches(matches))
    if best_match is None or best_match["score"] < min_match_score:
        return ROUTE_REVIEW, "No approved answer above the match threshold"

    # Rule 4: near-identical approved answer, safe to copy as it is.
    if best_match["score"] >= reuse_match_score and not best_match_mentions_other_client:
        return ROUTE_REUSE, "Approved answer is a near-identical match"

    # Rule 5: the answer needs adapting (or mentions another client), so draft one.
    return ROUTE_DRAFT, "Approved content is related but not identical"
