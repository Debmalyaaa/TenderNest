from app.services.client_names import find_other_client_names

KNOWN_CLIENTS = [
    {"name": "ICICI Bank", "aliases": ["ICICI Bank", "ICICI"], "industry": "banking"},
    {"name": "Axis Bank", "aliases": ["Axis Bank", "Axis"], "industry": "banking"},
    {"name": "Odd Co", "aliases": ["Bank", "OC", "Odd Co"], "industry": "retail"},
]


def test_finds_other_client_name() -> None:
    found = find_other_client_names("We built this for icici last year.", "HSBC", KNOWN_CLIENTS)
    assert "ICICI" in found


def test_current_client_is_excluded_even_by_alias() -> None:
    assert find_other_client_names("Great for ICICI Bank.", "icici", KNOWN_CLIENTS) == []
    assert find_other_client_names("Great for ICICI Bank.", "ICICI Bank", KNOWN_CLIENTS) == []


def test_partial_word_does_not_match() -> None:
    assert find_other_client_names("We handle taxes and taxis.", "HSBC", KNOWN_CLIENTS) == []


def test_short_and_generic_aliases_are_ignored() -> None:
    text = "The bank has an OC team."
    assert find_other_client_names(text, "HSBC", KNOWN_CLIENTS) == []
