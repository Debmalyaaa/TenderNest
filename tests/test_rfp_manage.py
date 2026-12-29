"""Rename and delete an RFP from the dashboard's three-dots menu. No keys, no network."""
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.graphs.checkpointer import get_checkpointer
from app.main_app import app
from app.models.answer import Answer
from app.models.chat_message import ChatMessage
from app.models.question import Question
from app.models.rfp import Rfp
from app.services import rfp_service
from tests.test_phase8 import make_approved, make_rfp

client = TestClient(app)


def test_rename_renames_every_version(db_session) -> None:
    parent = make_rfp(db_session)
    child = make_rfp(db_session, parent_rfp_id=parent.id, version=2)

    assert client.patch(f"/rfps/{child.id}", json={"client_name": "   "}).status_code == 400
    assert client.patch("/rfps/9999", json={"client_name": "X"}).status_code == 404
    processing = make_rfp(db_session, status="parsing")
    assert client.patch(f"/rfps/{processing.id}", json={"client_name": "X"}).status_code == 409

    response = client.patch(f"/rfps/{child.id}", json={"client_name": "  HSBC UK "})
    assert response.status_code == 200
    assert response.json()["client_name"] == "HSBC UK"
    db_session.expire_all()
    assert [db_session.get(Rfp, rfp.id).client_name for rfp in (parent, child)] == ["HSBC UK", "HSBC UK"]


def test_delete_removes_rfp_versions_and_their_data(db_session, tmp_path, monkeypatch) -> None:
    checkpointer = get_checkpointer(tmp_path / "checkpoints.db")
    monkeypatch.setattr(rfp_service, "get_checkpointer", lambda: checkpointer)
    uploaded_file = tmp_path / "upload.docx"
    uploaded_file.write_bytes(b"data")

    parent = make_rfp(db_session)
    child = make_rfp(db_session, parent_rfp_id=parent.id, version=2)
    child.file_path = str(uploaded_file)
    keep = make_rfp(db_session, client_name="Globex")
    make_approved(db_session, parent)
    make_approved(db_session, child)
    make_approved(db_session, keep)
    db_session.add(ChatMessage(rfp_id=child.id, role="user", content="hi"))
    db_session.commit()

    processing = make_rfp(db_session, status="drafting")
    assert client.delete(f"/rfps/{processing.id}").status_code == 409
    assert client.delete("/rfps/9999").status_code == 404

    assert client.delete(f"/rfps/{child.id}").status_code == 200
    db_session.expire_all()
    assert [rfp.id for rfp in db_session.scalars(select(Rfp)).all()] == [keep.id, processing.id]
    # Only the kept RFP's question and answer are left.
    assert db_session.scalar(select(func.count(Question.id))) == 1
    assert db_session.scalar(select(func.count(Answer.id))) == 1
    assert db_session.scalar(select(func.count(ChatMessage.id))) == 0
    assert not uploaded_file.exists()
