"""Parser tests. No AI keys needed: the model call is replaced by a fake function."""
import json
import re
import sys

import pymupdf
import pytest

from app.config import PROJECT_ROOT
from app.schemas.parsing import ParsedQuestion
from app.services.parser_service import extract_questions, read_document_blocks, split_into_chunks

sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
from make_sample_rfps import make_all_sample_rfps  # noqa: E402

FIXTURE_RFP_DIR = PROJECT_ROOT / "tests" / "fixtures" / "rfps"  # small RFPs made by scripts/make_sample_rfps.py
SAMPLE_RFP_DIR = PROJECT_ROOT / "sample_data" / "rfps"  # the manual-testing RFPs made by scripts/make_sample_documents.py


@pytest.fixture
def sample_folder(tmp_path):
    make_all_sample_rfps(tmp_path)
    return tmp_path


def expected_hsbc_texts(sample_folder) -> list[str]:
    expected = json.loads((sample_folder / "expected_questions.json").read_text(encoding="utf-8"))
    return [item["text"] for item in expected["hsbc_rfp.docx"]]


def test_pdf_blocks_contain_all_questions(sample_folder):
    joined_text = " ".join(read_document_blocks(sample_folder / "hsbc_rfp.pdf"))
    texts = expected_hsbc_texts(sample_folder)
    assert len(texts) == 18
    for text in texts:
        assert text in joined_text


def test_docx_blocks_contain_all_questions_and_table_rows(sample_folder):
    blocks = read_document_blocks(sample_folder / "hsbc_rfp.docx")
    joined_text = "\n".join(blocks)
    for text in expected_hsbc_texts(sample_folder):
        assert text in joined_text
    table_rows = [block for block in blocks if block.startswith("2.1 | ")]
    assert len(table_rows) == 1
    assert "Describe the delivery methodology" in table_rows[0]
    assert "" not in blocks  # empty blocks are skipped


def test_docx_blocks_are_in_reading_order(sample_folder):
    joined_text = "\n".join(read_document_blocks(sample_folder / "hsbc_rfp.docx"))
    assert joined_text.index("1.3 ") < joined_text.index("2.1 | ") < joined_text.index("3.1 ")


def test_committed_fixtures_match_the_generator(sample_folder):
    for file in sample_folder.iterdir():
        assert (FIXTURE_RFP_DIR / file.name).exists(), f"run scripts/make_sample_rfps.py: {file.name} is missing"
    committed = json.loads((FIXTURE_RFP_DIR / "expected_questions.json").read_text(encoding="utf-8"))
    generated = json.loads((sample_folder / "expected_questions.json").read_text(encoding="utf-8"))
    assert committed == generated
    for file_name in ("hsbc_rfp.pdf", "hsbc_rfp.docx", "small_test_rfp.docx", "large_test_rfp.docx"):
        assert len(read_document_blocks(FIXTURE_RFP_DIR / file_name)) > 0


@pytest.mark.parametrize("file_name, question_count", [
    ("hsbc_rfp.pdf", 30),
    ("northwind_insurance_rfp.pdf", 15),  # questions sit inside a table
    ("quick_test_rfp.pdf", 8),
])
def test_sample_rfps_have_the_planned_numbered_questions(file_name, question_count):
    blocks = read_document_blocks(SAMPLE_RFP_DIR / file_name)
    numbered = [block for block in blocks if re.match(r"^\d+\.\d*\s", block)]
    assert len(numbered) == question_count


def test_unsupported_file_type_raises(tmp_path):
    text_file = tmp_path / "notes.txt"
    text_file.write_text("hello")
    with pytest.raises(ValueError, match="PDF"):
        read_document_blocks(text_file)


def test_pdf_without_text_raises(tmp_path):
    empty_pdf = tmp_path / "scanned.pdf"
    pdf = pymupdf.open()
    pdf.new_page()
    pdf.save(str(empty_pdf))
    with pytest.raises(ValueError, match="no text layer"):
        read_document_blocks(empty_pdf)


def test_split_into_chunks_respects_limit_and_order():
    blocks = ["a" * 40, "b" * 40, "c" * 40]
    chunks = split_into_chunks(blocks, max_chars=90)
    assert chunks == ["a" * 40 + "\n" + "b" * 40, "c" * 40]


def test_split_into_chunks_keeps_huge_block_whole():
    huge_block = "x" * 500
    chunks = split_into_chunks(["small", huge_block, "tail"], max_chars=100)
    assert chunks == ["small", huge_block, "tail"]


def test_split_into_chunks_empty_input():
    assert split_into_chunks([]) == []


def make_question(text: str, number: str = "") -> ParsedQuestion:
    return ParsedQuestion(question_number=number, text=text)


def test_extract_questions_keeps_order_and_passes_context():
    calls = []

    def fake_extractor(chunk: str, previous_tail: str) -> list[ParsedQuestion]:
        calls.append((chunk, previous_tail))
        return [make_question(f"Question from {chunk}?")]

    questions = extract_questions(["first", "z" * 600 + "second"], fake_extractor)
    assert [q.text for q in questions] == ["Question from first?", f"Question from {'z' * 600}second?"]
    assert calls[0][1] == ""
    assert calls[1][1] == "first"  # a short chunk is passed whole as context
    # Long chunks give only the last 500 characters.
    extract_questions(["y" * 700, "next"], fake_extractor)
    assert calls[-1][1] == "y" * 500


def test_extract_questions_removes_overlap_duplicates():
    answers = {
        "chunk one": [make_question("What is your backup schedule?", "1.1")],
        "chunk two": [make_question("What is your backup schedule?", "1.1"), make_question("How is data encrypted?", "1.2")],
    }

    def fake_extractor(chunk: str, previous_tail: str) -> list[ParsedQuestion]:
        return answers[chunk]

    questions = extract_questions(["chunk one", "chunk two"], fake_extractor)
    assert [q.text for q in questions] == ["What is your backup schedule?", "How is data encrypted?"]


def test_extract_questions_prefix_duplicate_keeps_longer():
    # Cut-off question first, full question second.
    def cut_off_first(chunk: str, previous_tail: str) -> list[ParsedQuestion]:
        if chunk == "one":
            return [make_question("Describe your disaster recovery")]
        return [make_question("Describe your disaster recovery plan and RTO.")]

    questions = extract_questions(["one", "two"], cut_off_first)
    assert [q.text for q in questions] == ["Describe your disaster recovery plan and RTO."]

    # Full question first, cut-off copy second.
    def full_first(chunk: str, previous_tail: str) -> list[ParsedQuestion]:
        if chunk == "one":
            return [make_question("Describe your disaster recovery plan and RTO.")]
        return [make_question("Describe your disaster recovery")]

    questions = extract_questions(["one", "two"], full_first)
    assert [q.text for q in questions] == ["Describe your disaster recovery plan and RTO."]
