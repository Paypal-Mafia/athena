"""내 대화 목록과 수업 후 요약.

요약은 별도 스케줄러 없이 **조회할 때** 만든다. 수업이 끝난 뒤 들어오면
그때 만들어져 보이는 것으로 충분하고, 데모 규모에서 크론을 들일 이유가 없다.
"""
import json
from datetime import datetime, timedelta

import pytest
from django.utils import timezone

from qna.models import Answer, Conversation, Question
from qna.services import summary as summary_service


def add_turn(conversation, content, answer_text="답변"):
    question = Question.objects.create(
        class_offering=conversation.class_offering, author=conversation.owner,
        conversation=conversation, week=conversation.week, content=content,
    )
    Answer.objects.create(question=question, content=answer_text)
    return question


def yesterday_evening():
    local = timezone.localtime(timezone.now()) - timedelta(days=1)
    return timezone.make_aware(datetime.combine(local.date(), datetime.min.time())
                               .replace(hour=20))


def _reply(summary="어제 요약입니다.", questions=None):
    return json.dumps({
        "summary": summary,
        "questions": questions if questions is not None else [],
    }, ensure_ascii=False)


@pytest.mark.django_db
def test_listing_requires_enrollment(auth_client, offering):
    assert auth_client.get(f"/api/classes/{offering.id}/conversations").status_code == 403


@pytest.mark.django_db
def test_my_conversations_are_listed_newest_first(auth_client, offering, enrollment, user):
    older = Conversation.for_moment(user, offering, week=5, when=yesterday_evening())
    add_turn(older, "어제 질문")
    newer = Conversation.for_moment(user, offering, week=5)
    add_turn(newer, "오늘 질문")

    rows = auth_client.get(f"/api/classes/{offering.id}/conversations").json()

    assert [row["id"] for row in rows] == [newer.id, older.id]


@pytest.mark.django_db
def test_another_students_conversation_is_not_listed(
    auth_client, offering, enrollment, other_user
):
    theirs = Conversation.for_moment(other_user, offering, week=5)
    add_turn(theirs, "남의 질문")

    assert auth_client.get(f"/api/classes/{offering.id}/conversations").json() == []


@pytest.mark.django_db
def test_week_filter(auth_client, offering, enrollment, user):
    week5 = Conversation.for_moment(user, offering, week=5)
    add_turn(week5, "5주차 질문")
    week6 = Conversation.for_moment(user, offering, week=6)
    add_turn(week6, "6주차 질문")

    rows = auth_client.get(f"/api/classes/{offering.id}/conversations?week=6").json()

    assert [row["id"] for row in rows] == [week6.id]


@pytest.mark.django_db
def test_conversation_carries_its_turns_in_order(auth_client, offering, enrollment, user):
    """새로고침해도 대화가 보여야 한다 — 화면이 턴을 다시 받을 길이 여기뿐이다."""
    conversation = Conversation.for_moment(user, offering, week=5)
    add_turn(conversation, "선택 정렬이 왜 O(n^2)인가요?", "removeMin 때문입니다.")
    add_turn(conversation, "그럼 삽입 정렬은요?", "그쪽은 삽입이 O(n)입니다.")

    rows = auth_client.get(f"/api/classes/{offering.id}/conversations").json()

    turns = rows[0]["questions"]
    assert [turn["content"] for turn in turns] == [
        "선택 정렬이 왜 O(n^2)인가요?", "그럼 삽입 정렬은요?"]
    assert turns[0]["answer"] == "removeMin 때문입니다."


@pytest.mark.django_db
def test_turns_carry_evidence_spans_from_my_material(
    auth_client, offering, enrollment, user
):
    """대화 안에서도 근거를 눌러 자료 위에 다시 띄울 수 있어야 한다."""
    from qna.models import ClassMaterial

    ClassMaterial.objects.create(
        owner=user, class_offering=offering, week=5,
        filename="5주차.pdf", pages={"2": "우선순위 큐를 무순리스트로 구현"},
    )
    conversation = Conversation.for_moment(user, offering, week=5)
    question = Question.objects.create(class_offering=offering, author=user,
                                       conversation=conversation, week=5, content="질문")
    Answer.objects.create(question=question, content="답변", evidence_page=2,
                          evidence_quote="우선순위 큐를 무순리스트로 구현")

    rows = auth_client.get(f"/api/classes/{offering.id}/conversations").json()

    evidence = rows[0]["questions"][0]["evidence"]
    assert evidence["page"] == 2
    assert evidence["spans"] == [[0, 17]]


@pytest.mark.django_db
def test_a_finished_conversation_gets_summarized_on_read(
    auth_client, offering, enrollment, user, monkeypatch
):
    conversation = Conversation.for_moment(user, offering, week=5, when=yesterday_evening())
    add_turn(conversation, "선택 정렬이 왜 O(n^2)인가요?", "removeMin 때문입니다.")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(summary_service, "_call_model", lambda prompt: _reply())

    rows = auth_client.get(f"/api/classes/{offering.id}/conversations").json()

    assert rows[0]["summary"] == "어제 요약입니다."
    conversation.refresh_from_db()
    assert conversation.summarized_at is not None


@pytest.mark.django_db
def test_an_ongoing_conversation_is_not_summarized(
    auth_client, offering, enrollment, user, monkeypatch
):
    """수업이 아직 안 끝났는데 요약을 내보내면 반쪽짜리가 된다."""
    conversation = Conversation.for_moment(user, offering, week=5)
    add_turn(conversation, "진행 중 질문")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(summary_service, "_call_model",
                        lambda prompt: pytest.fail("진행 중인 대화를 요약하면 안 된다"))

    rows = auth_client.get(f"/api/classes/{offering.id}/conversations").json()

    assert rows[0]["summary"] == ""
    assert rows[0]["is_over"] is False


@pytest.mark.django_db
def test_an_already_summarized_conversation_is_left_alone(
    auth_client, offering, enrollment, user, monkeypatch
):
    """조회할 때마다 모델을 다시 부르면 돈과 시간이 샌다."""
    conversation = Conversation.for_moment(user, offering, week=5, when=yesterday_evening())
    add_turn(conversation, "질문")
    conversation.apply_summary({"summary": "이미 있는 요약", "rewrites": {}, "dropped": []})
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(summary_service, "_call_model",
                        lambda prompt: pytest.fail("이미 요약된 대화를 또 부르면 안 된다"))

    rows = auth_client.get(f"/api/classes/{offering.id}/conversations").json()

    assert rows[0]["summary"] == "이미 있는 요약"


@pytest.mark.django_db
def test_summary_failure_still_returns_the_list(
    auth_client, offering, enrollment, user, monkeypatch
):
    """요약이 실패해도 대화 목록은 열려야 한다."""
    conversation = Conversation.for_moment(user, offering, week=5, when=yesterday_evening())
    add_turn(conversation, "질문")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    def explode(prompt):
        raise RuntimeError("네트워크 실패")

    monkeypatch.setattr(summary_service, "_call_model", explode)

    response = auth_client.get(f"/api/classes/{offering.id}/conversations")

    assert response.status_code == 200
    assert response.json()[0]["summary"] == ""


@pytest.mark.django_db
def test_summarizing_rewrites_the_archive_entry(
    auth_client, offering, enrollment, user, monkeypatch
):
    """요약과 아카이브 재작성은 한 번에 일어난다."""
    conversation = Conversation.for_moment(user, offering, week=5, when=yesterday_evening())
    question = add_turn(conversation, "그럼 왜 O(n)이야?", "등비급수로 수렴합니다.")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(summary_service, "_call_model", lambda prompt: _reply(
        questions=[{"original_index": 0, "rewritten": "build-heap이 왜 O(n)인가요?"}]))

    auth_client.get(f"/api/classes/{offering.id}/conversations")

    question.refresh_from_db()
    assert question.archived_content == "build-heap이 왜 O(n)인가요?"


@pytest.mark.django_db
def test_a_conversation_without_answers_is_not_summarized(
    auth_client, offering, enrollment, user, monkeypatch
):
    conversation = Conversation.for_moment(user, offering, week=5, when=yesterday_evening())
    Question.objects.create(class_offering=offering, author=user,
                            conversation=conversation, week=5, content="답변 못 받은 질문")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(summary_service, "_call_model",
                        lambda prompt: pytest.fail("요약할 문답이 없다"))

    rows = auth_client.get(f"/api/classes/{offering.id}/conversations").json()

    assert rows[0]["summary"] == ""
