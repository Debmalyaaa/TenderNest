"""Turns an RFP file (PDF or Word) into an ordered list of questions."""
from pathlib import Path
from typing import Callable

import docx
from docx.table import Table
import pymupdf
from langchain_core.messages import HumanMessage, SystemMessage

from app.prompts import QUESTION_EXTRACTION_PROMPT
from app.schemas.parsing import ParsedQuestion, QuestionList
from app.services.ai_client import get_chat_model
from app.services.knowledge_base_service import normalize_question

CHUNK_MAX_CHARS = 3000
CONTEXT_TAIL_CHARS = 500


def read_pdf_blocks(file_path: Path) -> list[str]:
    blocks: list[str] = []
    with pymupdf.open(file_path) as pdf:
        for page in pdf:
            # sort=True gives reading order; each block is roughly one paragraph.
            for block in page.get_text("blocks", sort=True):
                is_text_block = block[6] == 0  # type 1 would be an image
                if is_text_block:
                    # Join wrapped lines into one line of text.
                    blocks.append(" ".join(block[4].split()))
    return blocks


def read_docx_blocks(file_path: Path) -> list[str]:
    blocks: list[str] = []
    document = docx.Document(str(file_path))
    # iter_inner_content gives paragraphs and tables in the order they appear.
    for item in document.iter_inner_content():
        if isinstance(item, Table):
            for row in item.rows:
                cell_texts = [cell.text.strip() for cell in row.cells]
                filled_cells = [text for text in cell_texts if text != ""]
                blocks.append(" | ".join(filled_cells))
        else:
            blocks.append(item.text.strip())
    return blocks


def read_document_blocks(file_path: str | Path) -> list[str]:
    """Return the text blocks of a PDF or DOCX file in reading order."""
    path = Path(file_path)
    extension = path.suffix.lower()
    if extension == ".pdf":
        raw_blocks = read_pdf_blocks(path)
    elif extension == ".docx":
        raw_blocks = read_docx_blocks(path)
    else:
        raise ValueError("Please upload a PDF (.pdf) or Word (.docx) file.")

    blocks = [block for block in raw_blocks if block.strip() != ""]
    if len(blocks) == 0:
        if extension == ".pdf":
            raise ValueError("This PDF has no text layer (it looks like a scan), so we can't read it. Please upload a text-based PDF or a Word file.")
        raise ValueError("This Word file has no text. Please check you uploaded the right file.")
    return blocks


def split_into_chunks(blocks: list[str], max_chars: int = CHUNK_MAX_CHARS) -> list[str]:
    """Group neighbouring blocks into chunks. A block is never cut in two."""
    chunks: list[str] = []
    current_blocks: list[str] = []
    current_length = 0
    for block in blocks:
        added_length = len(block) + 1  # +1 for the newline between blocks
        if len(current_blocks) > 0 and current_length + added_length > max_chars:
            chunks.append("\n".join(current_blocks))
            current_blocks = []
            current_length = 0
        current_blocks.append(block)
        current_length += added_length
    if len(current_blocks) > 0:
        chunks.append("\n".join(current_blocks))
    return chunks


def extract_questions_from_chunk(chunk: str, previous_tail: str) -> list[ParsedQuestion]:
    """Ask the fast model for the questions in one chunk (one model call)."""
    model = get_chat_model(fast=True).with_structured_output(QuestionList, method="function_calling")
    user_text = f"Previous text (context only):\n{previous_tail}\n\nText to extract questions from:\n{chunk}"
    result = model.invoke([SystemMessage(content=QUESTION_EXTRACTION_PROMPT), HumanMessage(content=user_text)])
    return result.questions


def remove_duplicate_questions(questions: list[ParsedQuestion]) -> list[ParsedQuestion]:
    """Chunk overlap can make the model return a question twice, or a cut-off copy of it."""
    kept: list[ParsedQuestion] = []
    kept_normalized: list[str] = []
    for question in questions:
        normalized = normalize_question(question.text)
        if normalized == "" or normalized in kept_normalized:
            continue
        if len(kept) > 0:
            last_normalized = kept_normalized[-1]
            if last_normalized.startswith(normalized):
                continue  # this one is a cut-off copy of the previous question
            if normalized.startswith(last_normalized):
                kept[-1] = question  # the previous one was cut off: keep the longer
                kept_normalized[-1] = normalized
                continue
        kept.append(question)
        kept_normalized.append(normalized)
    return kept


def extract_questions(
    chunks: list[str],
    extract_from_chunk: Callable[[str, str], list[ParsedQuestion]] | None = None,
) -> list[ParsedQuestion]:
    """Run the extractor on every chunk. Tests pass a fake extractor to avoid model calls."""
    if extract_from_chunk is None:
        extract_from_chunk = extract_questions_from_chunk

    all_questions: list[ParsedQuestion] = []
    for index, chunk in enumerate(chunks):
        previous_tail = ""
        if index > 0:
            previous_tail = chunks[index - 1][-CONTEXT_TAIL_CHARS:]
        all_questions.extend(extract_from_chunk(chunk, previous_tail))
    return remove_duplicate_questions(all_questions)


def parse_rfp_file(file_path: str | Path) -> list[ParsedQuestion]:
    blocks = read_document_blocks(file_path)
    chunks = split_into_chunks(blocks)
    return extract_questions(chunks)
