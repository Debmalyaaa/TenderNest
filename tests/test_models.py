from app.models import Answer, Question, Rfp
from app.models.constants import (
    ANSWER_ORIGIN_AI,
    ANSWER_ORIGIN_CUSTOM,
    QUESTION_STATUS_PENDING,
    RFP_STATUS_UPLOADED,
)


def test_rfp_with_question_and_two_answer_versions(db_session) -> None:
    rfp = Rfp(
        client_name="HSBC",
        client_industry="banking",
        file_name="hsbc_rfp.pdf",
        file_path="data/uploads/hsbc_rfp.pdf",
    )
    question = Question(order_no=1, text="How often do you back up data?")
    question.answers.append(Answer(version=1, text="Daily.", origin=ANSWER_ORIGIN_AI))
    question.answers.append(
        Answer(version=2, text="Daily, with hourly snapshots.", origin=ANSWER_ORIGIN_CUSTOM)
    )
    rfp.questions.append(question)

    db_session.add(rfp)
    db_session.commit()

    saved_rfp = db_session.get(Rfp, rfp.id)
    assert saved_rfp.version == 1
    assert saved_rfp.status == RFP_STATUS_UPLOADED
    assert len(saved_rfp.questions) == 1

    saved_question = saved_rfp.questions[0]
    assert saved_question.status == QUESTION_STATUS_PENDING
    assert saved_question.retrieved_matches == []
    assert [answer.version for answer in saved_question.answers] == [1, 2]
    assert saved_question.answers[1].text == "Daily, with hourly snapshots."
