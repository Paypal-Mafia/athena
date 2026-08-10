import json

import pytest

from qna.models import ClassMaterial, Question
from qna.services import answer as answer_service


def _reply(**fields):
    payload = {"answer": "1~7주차입니다.", "evidence_page": 0, "evidence_quote": ""}
    payload.update(fields)
    return json.dumps(payload, ensure_ascii=False)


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
    monkeypatch.setattr(answer_service, "_call_model", lambda prompt, model=None: _reply())

    response = auth_client.post(f"/api/classes/{offering.id}/questions", {
        "content": "중간고사 범위가 어디까지인가요?", "week": 7,
    }, format="json")

    assert response.status_code == 201
    assert response.json()["answer"] == "1~7주차입니다."
    assert response.json()["evidence"] is None   # 자료를 안 올렸으니 근거가 없다


# ── 강의자료 근거 ────────────────────────────────────────────

@pytest.mark.django_db
def test_my_material_is_sent_to_the_model(auth_client, offering, enrollment, user, monkeypatch):
    """자료를 올렸으면 그 주차 자료가 프롬프트에 실려야 한다.
    이게 빠지면 ChatGPT에 과목명만 알려주고 묻는 것과 같아진다."""
    ClassMaterial.objects.create(
        owner=user, class_offering=offering, week=7,
        filename="7주차.pdf", pages={"1": "힙 정렬은 제자리 정렬이다"},
    )
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    seen = {}

    def capture(prompt, model=None):
        seen["prompt"] = prompt
        return _reply()

    monkeypatch.setattr(answer_service, "_call_model", capture)

    auth_client.post(f"/api/classes/{offering.id}/questions", {
        "content": "힙 정렬이 뭔가요?", "week": 7,
    }, format="json")

    assert "힙 정렬은 제자리 정렬이다" in seen["prompt"]


@pytest.mark.django_db
def test_material_of_a_different_week_is_not_used(
    auth_client, offering, enrollment, user, monkeypatch
):
    ClassMaterial.objects.create(
        owner=user, class_offering=offering, week=3,
        filename="3주차.pdf", pages={"1": "3주차 내용"},
    )
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    seen = {}
    monkeypatch.setattr(answer_service, "_call_model",
                        lambda prompt, model=None: (seen.setdefault("prompt", prompt),
                                                    _reply())[1])

    auth_client.post(f"/api/classes/{offering.id}/questions", {
        "content": "질문", "week": 7,
    }, format="json")

    assert "3주차 내용" not in seen["prompt"]


@pytest.mark.django_db
def test_answer_carries_evidence_with_highlight_spans(
    auth_client, offering, enrollment, user, monkeypatch
):
    """근거 인용문이 자료에서 찾아지면 칠할 구간까지 함께 내려간다."""
    ClassMaterial.objects.create(
        owner=user, class_offering=offering, week=7,
        filename="7주차.pdf",
        pages={"1": "머리말", "2": "우선순위 큐를 무순리스트로 구현\n실행시간"},
    )
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(answer_service, "_call_model", lambda prompt, model=None: _reply(
        answer="무순리스트로 구현합니다.", evidence_page=2,
        evidence_quote="우선순위 큐를 무순리스트로 구현",
    ))

    response = auth_client.post(f"/api/classes/{offering.id}/questions", {
        "content": "어떻게 구현하나요?", "week": 7,
    }, format="json")

    evidence = response.json()["evidence"]
    assert evidence["page"] == 2
    assert evidence["quote"] == "우선순위 큐를 무순리스트로 구현"
    assert evidence["spans"] == [[0, 17]]


# ── 이어지는 대화 ────────────────────────────────────────────

def _capture_prompt(monkeypatch, seen):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    def capture(prompt, model=None):
        seen.append(prompt)
        return _reply(answer="답변입니다.")

    monkeypatch.setattr(answer_service, "_call_model", capture)


@pytest.mark.django_db
def test_question_is_attached_to_a_conversation(auth_client, offering, enrollment, monkeypatch):
    _capture_prompt(monkeypatch, [])

    auth_client.post(f"/api/classes/{offering.id}/questions", {
        "content": "선택 정렬이 왜 O(n^2)인가요?", "week": 5,
    }, format="json")

    question = Question.objects.get()
    assert question.conversation is not None
    assert question.conversation.owner_id == question.author_id


@pytest.mark.django_db
def test_follow_up_question_carries_the_earlier_turn(
    auth_client, offering, enrollment, monkeypatch
):
    """"그럼 왜 O(n)이야?"는 앞 문답 없이는 뜻이 통하지 않는다."""
    seen = []
    _capture_prompt(monkeypatch, seen)

    auth_client.post(f"/api/classes/{offering.id}/questions", {
        "content": "선택 정렬이 왜 O(n^2)인가요?", "week": 5,
    }, format="json")
    auth_client.post(f"/api/classes/{offering.id}/questions", {
        "content": "그럼 삽입 정렬은요?", "week": 5,
    }, format="json")

    assert "이전 대화" not in seen[0]              # 첫 질문엔 이력이 없다
    history = seen[1].split("=== 이전 대화 ===")[1]
    assert "선택 정렬이 왜 O(n^2)인가요?" in history
    assert "답변입니다." in history


@pytest.mark.django_db
def test_a_different_week_does_not_inherit_the_context(
    auth_client, offering, enrollment, monkeypatch
):
    """주차가 바뀌면 근거 자료가 바뀐다. 맥락을 이어받으면 엉뚱한 답이 된다."""
    seen = []
    _capture_prompt(monkeypatch, seen)

    auth_client.post(f"/api/classes/{offering.id}/questions", {
        "content": "5주차 질문", "week": 5,
    }, format="json")
    auth_client.post(f"/api/classes/{offering.id}/questions", {
        "content": "6주차 질문", "week": 6,
    }, format="json")

    assert "5주차 질문" not in seen[1]


@pytest.mark.django_db
def test_unanswered_questions_are_left_out_of_the_history(
    auth_client, offering, enrollment, user, monkeypatch
):
    """답변이 없는 질문을 이력에 넣으면 "답변: " 뒤가 비어 모델이 혼란스러워한다."""
    Question.objects.create(class_offering=offering, author=user, week=5,
                            content="답변 없는 앞 질문")
    seen = []
    _capture_prompt(monkeypatch, seen)

    auth_client.post(f"/api/classes/{offering.id}/questions", {
        "content": "이어지는 질문", "week": 5,
    }, format="json")

    assert "답변 없는 앞 질문" not in seen[0]


@pytest.mark.django_db
def test_another_students_questions_never_enter_my_context(
    auth_client, offering, enrollment, other_user, monkeypatch
):
    from classes.models import Enrollment
    Enrollment.objects.create(user=other_user, class_offering=offering)
    theirs = Question.objects.create(class_offering=offering, author=other_user,
                                     week=5, content="남의 질문")
    from qna.models import Answer
    Answer.objects.create(question=theirs, content="남의 답변")

    seen = []
    _capture_prompt(monkeypatch, seen)

    auth_client.post(f"/api/classes/{offering.id}/questions", {
        "content": "내 질문", "week": 5,
    }, format="json")

    assert "남의 질문" not in seen[0]


@pytest.mark.django_db
def test_evidence_has_no_spans_for_a_reader_without_the_material(
    offering, enrollment, user, other_user, monkeypatch
):
    """근거 인용문은 공유되지만, 칠할 자리는 자기 자료가 있는 사람에게만 생긴다.
    원본을 공유하지 않는다는 설계가 API에서도 지켜져야 한다."""
    from classes.models import Enrollment
    from rest_framework.test import APIClient

    ClassMaterial.objects.create(
        owner=user, class_offering=offering, week=7,
        filename="7주차.pdf", pages={"2": "우선순위 큐를 무순리스트로 구현"},
    )
    question = Question.objects.create(
        class_offering=offering, author=user, week=7, content="어떻게 구현하나요?"
    )
    from qna.models import Answer
    Answer.objects.create(
        question=question, content="무순리스트로 구현합니다.",
        evidence_page=2, evidence_quote="우선순위 큐를 무순리스트로 구현",
    )
    Enrollment.objects.create(user=other_user, class_offering=offering)
    reader = APIClient()
    reader.force_authenticate(user=other_user)

    response = reader.get(f"/api/classes/{offering.id}/questions")

    evidence = response.json()["results"][0]["evidence"]
    assert evidence["page"] == 2
    assert evidence["quote"] == "우선순위 큐를 무순리스트로 구현"
    assert evidence["spans"] == []   # 남의 자료는 볼 수 없으니 칠할 자리가 없다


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
