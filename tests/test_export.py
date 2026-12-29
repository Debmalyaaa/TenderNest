"""Phase 7: Word / Excel export. No keys needed."""
import zipfile

import pytest
from docx import Document
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.main_app import app
from app.models.answer import Answer
from app.models.question import Question
from app.models.rfp import Rfp
from app.services import export_service

client = TestClient(app)

REF_ID = "chroma-secret-ref-123"
LEAKY_TEXT = "Past bid Company doc ICICI 0.87 chroma-secret-ref-123 Bid Manager"


@pytest.fixture(autouse=True)
def exports_in_temp_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(export_service, "EXPORTS_DIR", tmp_path / "exports")


def add_question(db_session, rfp, order_no, number, status, answer_text=None, section="Security"):
    """Internal fields (ref_id, score, source title) are filled on purpose to prove they never leak."""
    match = {"ref_id": REF_ID, "title": "Past bid: ICICI 2025", "client": "ICICI Bank", "score": 0.87}
    question = Question(
        rfp_id=rfp.id, order_no=order_no, question_number=number, section=section,
        text=f"Question text {order_no}?", status=status, retrieved_matches=[match],
    )
    db_session.add(question)
    db_session.flush()
    if answer_text is not None:
        db_session.add(Answer(question_id=question.id, version=1, text="old draft", origin="ai"))
        db_session.add(
            Answer(question_id=question.id, version=2, text=answer_text, origin="custom",
                   source_refs=[match], match_score=0.87, approved_by="Bid Manager")
        )


def make_rfp(db_session, status="in_review") -> Rfp:
    rfp = Rfp(client_name="HSBC", client_industry="banking", file_name="a.pdf", file_path="a.pdf", status=status)
    db_session.add(rfp)
    db_session.flush()
    add_question(db_session, rfp, 1, "1.1", "done_by_ai", "We back up daily.")
    add_question(db_session, rfp, 2, "", "approved", "We use AES-256.", section="Data")
    add_question(db_session, rfp, 3, "3.1", "rejected", "ignored text", section="Data")
    add_question(db_session, rfp, 4, "4.1", "edited_and_approved", "Final edited answer.", section="Data")
    db_session.commit()
    return rfp


def docx_text(path) -> str:
    return "\n".join(paragraph.text for paragraph in Document(str(path)).paragraphs)


def assert_no_internal_text(text: str) -> None:
    for forbidden in ["chroma-secret-ref-123", "Past bid", "Company doc", "ICICI", "0.87", "Bid Manager", "old draft"]:
        assert forbidden not in text


def test_rows_order_placeholder_and_status(db_session) -> None:
    rfp = make_rfp(db_session)
    rows = export_service.get_export_rows(db_session, rfp.id)
    assert [row["number"] for row in rows] == ["1.1", "2", "3.1", "4.1"]
    assert rows[0]["answer"] == "We back up daily."  # latest version, not "old draft"
    assert rows[2]["answer"] == "To be discussed with the client."
    assert [row["status"] for row in rows] == ["Answered", "Answered", "To be discussed", "Answered"]


def test_docx_export(db_session) -> None:
    rfp = make_rfp(db_session)
    response = client.get(f"/rfps/{rfp.id}/export?format=docx")
    assert response.status_code == 200
    assert "wordprocessingml" in response.headers["content-type"]
    assert "hsbc_rfp_v1_response.docx" in response.headers["content-disposition"]

    path = export_service.EXPORTS_DIR / "hsbc_rfp_v1_response.docx"
    text = docx_text(path)
    assert "Response to HSBC RFP" in text
    assert "Prepared by ABC Technologies" in text
    positions = [text.index(piece) for piece in [
        "1.1 Question text 1?", "We back up daily.", "2 Question text 2?", "We use AES-256.",
        "3.1 Question text 3?", "To be discussed with the client.", "4.1 Question text 4?", "Final edited answer.",
    ]]
    assert positions == sorted(positions)
    assert "ignored text" not in text
    assert_no_internal_text(text)


def test_xlsx_export(db_session) -> None:
    rfp = make_rfp(db_session)
    response = client.get(f"/rfps/{rfp.id}/export?format=xlsx")
    assert response.status_code == 200
    assert "spreadsheetml" in response.headers["content-type"]

    sheet = load_workbook(export_service.EXPORTS_DIR / "hsbc_rfp_v1_response.xlsx")["Compliance Matrix"]
    rows = [[cell for cell in row] for row in sheet.iter_rows(values_only=True)]
    assert rows[0] == ["No.", "Section", "Requirement / Question", "Response", "Status"]
    assert rows[3] == ["3.1", "Data", "Question text 3?", "To be discussed with the client.", "To be discussed"]
    assert rows[4][3] == "Final edited answer."
    assert len(rows) == 5
    assert sheet.freeze_panes == "A2"
    assert_no_internal_text(str(rows))


def test_both_gives_zip(db_session) -> None:
    rfp = make_rfp(db_session)
    response = client.get(f"/rfps/{rfp.id}/export?format=both")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"
    zip_path = export_service.EXPORTS_DIR / "hsbc_rfp_v1_response.zip"
    with zipfile.ZipFile(zip_path) as zip_file:
        assert sorted(zip_file.namelist()) == ["hsbc_rfp_v1_response.docx", "hsbc_rfp_v1_response.xlsx"]


def test_not_ready_while_questions_need_review(db_session) -> None:
    rfp = make_rfp(db_session)
    add_question(db_session, rfp, 5, "5.1", "needs_review")
    db_session.commit()
    response = client.get(f"/rfps/{rfp.id}/export?format=docx")
    assert response.status_code == 409
    assert response.json()["detail"] == "This RFP can't be exported yet: 1 thing needs fixing first."


def test_not_ready_while_processing(db_session) -> None:
    rfp = make_rfp(db_session, status="drafting")
    assert client.get(f"/rfps/{rfp.id}/export").status_code == 409


def test_other_client_name_blocks_export(db_session) -> None:
    rfp = make_rfp(db_session)
    add_question(db_session, rfp, 5, "4.2", "approved", "As we did for ICICI, we back up daily.")
    db_session.commit()
    response = client.get(f"/rfps/{rfp.id}/export?format=docx")
    assert response.status_code == 409
    assert "can't be exported yet" in response.json()["detail"]


def test_bad_format_and_unknown_rfp(db_session) -> None:
    rfp = make_rfp(db_session)
    assert client.get(f"/rfps/{rfp.id}/export?format=pdf").status_code == 400
    assert client.get("/rfps/9999/export?format=docx").status_code == 404


def test_find_export_issues_lists_everything_in_plain_language(db_session) -> None:
    rfp = make_rfp(db_session)
    add_question(db_session, rfp, 5, "5.1", "needs_review")
    add_question(db_session, rfp, 6, "", "pending")
    add_question(db_session, rfp, 7, "5.2", "approved", "As we did for ICICI Bank and ICICI, we back up daily.")
    db_session.commit()

    issues = export_service.find_export_issues(db_session, rfp.id)
    assert [issue["question_label"] for issue in issues] == ["Question 5.1", "Question 6", "Question 5.2"]
    assert issues[0]["problem"] == "This question still needs your decision."
    assert issues[0]["how_to_fix"] == "Open its card in the chat and approve, edit or reject it."
    assert issues[0]["question_text"] == "Question text 5?"
    assert issues[2]["problem"] == "The answer mentions ICICI Bank, another client."  # not "ICICI" too
    assert issues[2]["how_to_fix"] == "Click the question, choose Edit answer and remove the name."
    assert issues[2]["question_id"] is not None


def test_find_export_issues_for_processing_failed_and_ready(db_session) -> None:
    processing = make_rfp(db_session, status="drafting")
    issues = export_service.find_export_issues(db_session, processing.id)
    assert issues == [
        {"question_id": None, "question_label": "", "question_text": "",
         "problem": "We're still reading this RFP.", "how_to_fix": "Wait until processing finishes."}
    ]
    failed = make_rfp(db_session, status="failed")
    assert export_service.find_export_issues(db_session, failed.id)[0]["problem"].startswith("We couldn't finish")
    assert export_service.find_export_issues(db_session, make_rfp(db_session).id) == []


def test_export_check_endpoint(db_session) -> None:
    ready = make_rfp(db_session)
    assert client.get(f"/rfps/{ready.id}/export/check").json() == {"ready": True, "issues": []}

    add_question(db_session, ready, 5, "5.1", "needs_review")
    db_session.commit()
    body = client.get(f"/rfps/{ready.id}/export/check").json()
    assert body["ready"] is False
    assert len(body["issues"]) == 1
    assert client.get("/rfps/9999/export/check").status_code == 404
