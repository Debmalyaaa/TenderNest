"""Full pipeline and /rfps API tests. No keys: parser, classifier model and drafter are fakes."""
import pytest
from fastapi.testclient import TestClient

from app.graphs import question_graph
from app.main_app import app
from app.models.rfp import Rfp
from app.routers import rfps as rfps_router
from app.schemas.classification import ClassificationResult
from app.schemas.parsing import ParsedQuestion
from app.services import classifier_service, drafting_service, parser_service, pipeline_service, retrieval_service
from tests.kb_fixture import build_documents_from_fixtures

client = TestClient(app)

# Exact text of a knowledge-base question: fake embeddings give it similarity 1.0.
BACKUP_QUESTION = "What is your backup schedule?"
PRICING_QUESTION = "Provide your annual fee for application support."
UNKNOWN_QUESTION = "Do you provide on-site crèche facilities for the staff?"


def fake_classify_batch(batch_texts: list[str]) -> list[ClassificationResult]:
    return [ClassificationResult(question_index=i, category="general", confidence=0.95) for i in range(len(batch_texts))]


@pytest.fixture
def pipeline_setup(db_session, loaded_store, fake_embeddings, question_graph_for_tests, monkeypatch):
    """Patch every outside dependency of the pipeline."""
    monkeypatch.setattr(classifier_service, "classify_batch_with_llm", fake_classify_batch)
    monkeypatch.setattr(retrieval_service, "get_embeddings", lambda: fake_embeddings)
    monkeypatch.setattr(retrieval_service, "get_vector_store", lambda embeddings=None: loaded_store)
    monkeypatch.setattr(question_graph, "get_question_graph", lambda: question_graph_for_tests)
    monkeypatch.setattr(drafting_service, "draft_answer", lambda text, matches, client_name: "Drafted.")


def make_rfp(db_session) -> int:
    rfp = Rfp(client_name="HSBC", client_industry="banking", file_name="hsbc.docx", file_path="hsbc.docx", status="uploaded")
    db_session.add(rfp)
    db_session.commit()
    return rfp.id


def fake_parse(texts: list[str]):
    return lambda file_path: [ParsedQuestion(question_number=f"{i}.1", section="S", text=t) for i, t in enumerate(texts, 1)]


def test_knowledge_base_has_the_backup_question() -> None:
    documents, _ = build_documents_from_fixtures()
    assert BACKUP_QUESTION in [document.page_content for document in documents]


def test_full_pipeline_and_api(db_session, pipeline_setup, monkeypatch) -> None:
    monkeypatch.setattr(parser_service, "parse_rfp_file", fake_parse([BACKUP_QUESTION, PRICING_QUESTION, UNKNOWN_QUESTION]))
    rfp_id = make_rfp(db_session)

    pipeline_service.run_rfp_pipeline(rfp_id)

    detail = client.get(f"/rfps/{rfp_id}").json()
    assert detail["status"] == "in_review"
    assert detail["counts"] == {"total": 3, "done_by_ai": 1, "needs_review": 2, "resolved": 0, "pending": 0}
    backup, pricing, unknown = detail["questions"]
    assert [q["order_no"] for q in detail["questions"]] == [1, 2, 3]

    assert backup["status"] == "done_by_ai"
    assert backup["category"] == "general"
    assert backup["current_answer"]["origin"] == "library"
    assert backup["current_answer"]["match_score"] == 1.0
    assert len(backup["retrieved_matches"]) == 5

    assert pricing["category"] == "pricing"
    assert pricing["classifier_confidence"] == 1.0
    assert pricing["status"] == "needs_review"
    assert pricing["review_reason"] == "Sensitive topic: a person decides"
    assert pricing["current_answer"] is None  # sensitive: no AI answer

    assert unknown["status"] == "needs_review"
    assert unknown["review_reason"] == "No approved answer above the match threshold"

    summary = client.get("/rfps").json()
    assert [item["id"] for item in summary] == [rfp_id]
    assert summary[0]["counts"]["needs_review"] == 2
    assert "questions" not in summary[0]


def test_pipeline_completes_when_nothing_needs_a_person(db_session, pipeline_setup, monkeypatch) -> None:
    monkeypatch.setattr(parser_service, "parse_rfp_file", fake_parse([BACKUP_QUESTION]))
    rfp_id = make_rfp(db_session)
    pipeline_service.run_rfp_pipeline(rfp_id)
    assert client.get(f"/rfps/{rfp_id}").json()["status"] == "completed"


def test_parse_error_marks_rfp_failed(db_session, pipeline_setup, monkeypatch) -> None:
    def broken_parser(file_path):
        raise ValueError("This PDF has no text layer; scanned PDFs are not supported")

    monkeypatch.setattr(parser_service, "parse_rfp_file", broken_parser)
    rfp_id = make_rfp(db_session)
    pipeline_service.run_rfp_pipeline(rfp_id)

    detail = client.get(f"/rfps/{rfp_id}").json()
    assert detail["status"] == "failed"
    assert "no text layer" in detail["error_message"]


def test_one_failing_question_does_not_stop_the_others(db_session, pipeline_setup, monkeypatch) -> None:
    monkeypatch.setattr(parser_service, "parse_rfp_file", fake_parse([BACKUP_QUESTION, UNKNOWN_QUESTION]))
    real_run = question_graph.run_question_graph

    def run_or_fail(question_id: int, rfp_client: str) -> dict:
        if question_id == first_question_id():
            raise RuntimeError("model exploded")
        return real_run(question_id, rfp_client)

    def first_question_id() -> int:
        return client.get(f"/rfps/{rfp_id}").json()["questions"][0]["id"]

    monkeypatch.setattr(question_graph, "run_question_graph", run_or_fail)
    rfp_id = make_rfp(db_session)
    pipeline_service.run_rfp_pipeline(rfp_id)

    detail = client.get(f"/rfps/{rfp_id}").json()
    assert detail["status"] == "in_review"
    first, second = detail["questions"]
    assert first["status"] == "needs_review"
    assert first["review_reason"] == "Processing error: model exploded"
    assert second["status"] == "needs_review"  # processed normally (no match)


def test_stuck_rfps_are_failed_at_startup(db_session) -> None:
    rfp_id = make_rfp(db_session)
    db_session.get(Rfp, rfp_id).status = "drafting"
    db_session.commit()
    uploaded_id = make_rfp(db_session)  # uploaded but never started also counts as stuck

    pipeline_service.mark_stuck_rfps_as_failed()

    detail = client.get(f"/rfps/{rfp_id}").json()
    assert detail["status"] == "failed"
    assert detail["error_message"] == "Server restarted during processing. Please upload again."
    assert client.get(f"/rfps/{uploaded_id}").json()["status"] == "failed"


def test_get_unknown_rfp_is_404(db_session) -> None:
    response = client.get("/rfps/999")
    assert response.status_code == 404
    assert response.json()["detail"] == "We couldn't find this RFP."


@pytest.fixture
def upload_setup(db_session, tmp_path, monkeypatch):
    started = []
    monkeypatch.setattr(rfps_router, "run_rfp_pipeline", lambda rfp_id: started.append(rfp_id))
    monkeypatch.setattr(rfps_router, "UPLOADS_DIR", tmp_path / "uploads")
    return started


def upload(file_name: str, content: bytes = b"data", client_name: str = "HSBC"):
    return client.post(
        "/rfps",
        files={"file": (file_name, content)},
        data={"client_name": client_name, "client_industry": "banking"},
    )


def test_upload_ok(upload_setup, tmp_path) -> None:
    response = upload("../../my rfp (final).docx")
    assert response.status_code == 200
    rfp_id = response.json()["rfp_id"]
    assert upload_setup == [rfp_id]  # background task started

    detail = client.get(f"/rfps/{rfp_id}").json()
    assert detail["status"] == "uploaded"
    assert detail["file_name"] == "my_rfp__final_.docx"
    saved_files = list((tmp_path / "uploads").iterdir())
    assert len(saved_files) == 1 and saved_files[0].name.endswith("_my_rfp__final_.docx")


def test_upload_validation(upload_setup, monkeypatch) -> None:
    assert upload("notes.txt").status_code == 400
    assert upload("a.docx", client_name="   ").status_code == 400
    missing_client = client.post("/rfps", files={"file": ("a.pdf", b"x")})
    assert missing_client.status_code == 422

    monkeypatch.setattr(rfps_router, "MAX_UPLOAD_BYTES", 5)
    assert upload("a.pdf", content=b"123456").status_code == 400
    assert upload_setup == []  # nothing was started


def test_upload_empty_file_and_long_name(upload_setup, tmp_path) -> None:
    response = upload("a.pdf", content=b"")
    assert response.status_code == 400
    assert response.json()["detail"] == "That file is empty. Please choose another one."

    assert upload(("x" * 400) + ".docx").status_code == 200
    stored_name = list((tmp_path / "uploads").iterdir())[0].name
    assert len(stored_name) < 150 and stored_name.endswith(".docx")
