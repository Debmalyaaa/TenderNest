"""decide_route: every rule, and the order of the rules."""
from app.services.routing_service import (
    ROUTE_DRAFT, ROUTE_REUSE, ROUTE_REVIEW, decide_route, get_usable_matches,
)

THRESHOLDS = {"confidence_threshold": 0.7, "min_match_score": 0.60, "reuse_match_score": 0.90}


def match(score: float, usable: bool = True) -> dict:
    return {"ref_id": "x", "score": score, "usable": usable}


def route(category="general", confidence=0.95, matches=None, mentions_other_client=False) -> tuple[str, str]:
    if matches is None:
        matches = [match(0.95)]
    return decide_route(category, confidence, matches, best_match_mentions_other_client=mentions_other_client, **THRESHOLDS)


def test_sensitive_beats_everything() -> None:
    for category in ["pricing", "legal", "security", "new_commitment"]:
        # Low confidence and a perfect match do not matter.
        assert route(category, confidence=0.1, matches=[match(1.0)]) == (ROUTE_REVIEW, "Sensitive topic: a person decides")


def test_low_confidence_goes_to_review() -> None:
    assert route(confidence=0.69) == (ROUTE_REVIEW, "Unsure how to classify this question")
    assert route(confidence=0.7)[0] == ROUTE_REUSE  # equal to the threshold is fine


def test_no_usable_match_goes_to_review() -> None:
    reason = "No approved answer above the match threshold"
    assert route(matches=[]) == (ROUTE_REVIEW, reason)
    assert route(matches=[match(0.59)]) == (ROUTE_REVIEW, reason)
    # A perfect match that is not usable does not count.
    assert route(matches=[match(1.0, usable=False)]) == (ROUTE_REVIEW, reason)
    assert route(matches=[match(0.6)])[0] == ROUTE_DRAFT


def test_high_score_is_reused() -> None:
    assert route(matches=[match(0.90)])[0] == ROUTE_REUSE
    assert route(matches=[match(0.5), match(0.97)])[0] == ROUTE_REUSE


def test_reuse_blocked_by_other_client_name_becomes_draft() -> None:
    assert route(matches=[match(0.99)], mentions_other_client=True)[0] == ROUTE_DRAFT


def test_middle_score_is_drafted() -> None:
    assert route(matches=[match(0.75)])[0] == ROUTE_DRAFT


def test_unusable_matches_are_ignored_for_scores() -> None:
    matches = [match(0.99, usable=False), match(0.75)]
    assert route(matches=matches)[0] == ROUTE_DRAFT
    assert get_usable_matches(matches) == [match(0.75)]
