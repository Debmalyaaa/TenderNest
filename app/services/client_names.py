"""Finds other clients' names in a text, so we never leak them into an answer."""
import re

# Words that are too common to count as a client name on their own.
GENERIC_WORDS = ["bank", "ltd", "limited", "retail", "group", "inc"]


def find_other_client_names(text: str, current_client: str, known_clients: list[dict]) -> list[str]:
    """Return the aliases of every OTHER known client that appear in the text.

    known_clients looks like [{"name": "ICICI Bank", "aliases": ["ICICI Bank", "ICICI"], ...}].
    """
    current_client_lower = current_client.strip().lower()
    names_found: list[str] = []

    for client in known_clients:
        all_names = [client["name"]] + client["aliases"]
        all_names_lower = [name.lower() for name in all_names]

        # Skip the client this RFP is for: its own name is allowed in answers.
        if current_client_lower in all_names_lower:
            continue

        for alias in client["aliases"]:
            if len(alias) < 3:
                continue
            if alias.lower() in GENERIC_WORDS:
                continue
            # \b means "word boundary", so "Axis" does not match inside "taxis".
            pattern = r"\b" + re.escape(alias) + r"\b"
            if re.search(pattern, text, flags=re.IGNORECASE):
                names_found.append(alias)

    return names_found


def find_other_client_display_names(text: str, current_client: str, known_clients: list[dict]) -> list[str]:
    """Like find_other_client_names, but each client is named once, in its fullest form.

    "ICICI Bank" and its alias "ICICI" both match the same words, so we show only "ICICI Bank".
    """
    found = list(dict.fromkeys(find_other_client_names(text, current_client, known_clients)))
    # Drop a name when a longer found name contains it as a whole word.
    return [
        name for name in found
        if not any(other != name and re.search(r"\b" + re.escape(name) + r"\b", other, re.IGNORECASE) for other in found)
    ]


def join_names(names: list[str]) -> str:
    return " and ".join(names) if len(names) <= 2 else ", ".join(names[:-1]) + " and " + names[-1]
