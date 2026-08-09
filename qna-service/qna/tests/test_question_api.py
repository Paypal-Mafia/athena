import pytest

from qna.models import Question
from qna.services import answer as answer_service


@pytest.mark.django_db
def test_posting_question_without_enrollment_is_forbidden(auth_client, offering):
    response = auth_client.post(f"/api/classes/{offering.id}/questions", {
        "content": "중간고사 범위가 어디까지인가요?", "week": 7,
    }, format="json")

    assert response.status_code == 403


@pytest.mark.django_db
def test_listing_questions_without_enrollment_is_forbidden(auth_client, offering):
    response = auth_client.get(f"/api/classes/{offering.id}/questions")

    assert response.status_code == 403


@pytest.mark.django_db
def test_question_is_saved_even_without_api_key(auth_client, offering, enrollment, monkeypatch):
    """AI가 죽어도 게시판은 살아있어야 한다."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    response = auth_client.post(f"/api/classes/{offering.id}/questions", {
        "content": "중간고사 범위가 어디까지인가요?", "week": 7,
    }, format="json")

    assert response.status_code == 201
    assert response.json()["answer"] is None
    assert Question.objects.count() == 1


@pytest.mark.django_db
def test_question_gets_answer_when_model_responds(
    auth_client, offering, enrollment, monkeypatch
):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(answer_service, "_call_model", lambda prompt: "1~7주차입니다.")

    response = auth_client.post(f"/api/classes/{offering.id}/questions", {
        "content": "중간고사 범위가 어디까지인가요?", "week": 7,
    }, format="json")

    assert response.status_code == 201
    assert response.json()["answer"] == "1~7주차입니다."


@pytest.mark.django_db
@pytest.mark.parametrize("bad_week", [0, 17, -1])
def test_week_outside_1_to_16_is_rejected(auth_client, offering, enrollment, bad_week):
    response = auth_client.post(f"/api/classes/{offering.id}/questions", {
        "content": "질문", "week": bad_week,
    }, format="json")

    assert response.status_code == 400


@pytest.mark.django_db
def test_questions_are_listed_newest_first(auth_client, offering, enrollment, user):
    older = Question.objects.create(
        class_offering=offering, author=user, week=1, content="먼저 쓴 질문"
    )
    newer = Question.objects.create(
        class_offering=offering, author=user, week=2, content="나중에 쓴 질문"
    )

    response = auth_client.get(f"/api/classes/{offering.id}/questions")

    assert response.status_code == 200
    assert [row["id"] for row in response.json()["results"]] == [newer.id, older.id]


@pytest.mark.django_db
def test_overlong_question_is_rejected(auth_client, offering, enrollment):
    response = auth_client.post(f"/api/classes/{offering.id}/questions", {
        "content": "가" * 2001, "week": 3,
    }, format="json")

    assert response.status_code == 400
    assert Question.objects.count() == 0


@pytest.mark.django_db
def test_question_detail_includes_author_name(auth_client, offering, enrollment, user):
    question = Question.objects.create(
        class_offering=offering, author=user, week=3, content="질문 내용"
    )

    response = auth_client.get(f"/api/questions/{question.id}")

    assert response.status_code == 200
    assert response.json()["author_name"] == "서현정"
    assert response.json()["week"] == 3
