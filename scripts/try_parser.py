"""Parses one RFP file with the real AI model and prints the questions found. Costs a few model calls.

Run from the project root:  python scripts/try_parser.py sample_data/rfps/quick_test_rfp.pdf
"""
import sys
from pathlib import Path

# Lets "from app..." work when this file is run directly as a script.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.parser_service import parse_rfp_file  # noqa: E402


def main() -> None:
    if len(sys.argv) != 2:
        print("Usage: python scripts/try_parser.py <path to a .pdf or .docx file>")
        sys.exit(1)

    try:
        questions = parse_rfp_file(sys.argv[1])
    except RuntimeError as error:
        # get_chat_model raises RuntimeError when .env is missing keys.
        print(f"AI is not configured: {error}. Copy .env.example to .env and fill in the keys.")
        sys.exit(1)
    except (ValueError, FileNotFoundError) as error:
        print(f"Could not read the file: {error}")
        sys.exit(1)

    for position, question in enumerate(questions, start=1):
        print(f"{position}. [{question.question_number}] ({question.section}) {question.text}")
    print(f"\nFound {len(questions)} questions")


main()
