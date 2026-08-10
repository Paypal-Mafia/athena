"""요약 결과를 저장하고, 아카이브가 재작성된 질문을 보여주는지.

후배가 보는 "선배 질문"에 맥락 없는 조각이 남으면 안 된다. 이 파일이 그
경계를 지킨다.
"""
import pytest

from qna.models import Answer, Conversation, Question


@pytest.fixture
def conversation(user, offering):
    return Conversation.for_moment(user, offering, week=5)


def add_turn(conversation, content, answer_text="답변"):
    question = Question.objects.create(
        class_offering=conversation.class_offering, author=conversation.owner,
        conversation=conversation, week=conversation.week, content=content,
    )
    Answer.objects.create(question=question, content=answer_text)
    return question


# ── 저장 ────────────────────────────────────────────────────

@pytest.mark.django_db
def test_apply_summary_stores_the_text(conversation):
    add_turn(conversation, "질문")

    conversation.apply_summary({"summary": "오늘 요약", "rewrites": {}, "dropped": []})

    conversation.refresh_from_db()
    assert conversation.summary == "오늘 요약"
    assert conversation.summarized_at is not None


@pytest.mark.django_db
def test_apply_summary_stores_the_rewritten_question(conversation):
    question = add_turn(conversation, "그럼 왜 O(n)이야?")

    conversation.apply_summary({
        "summary": "요약", "rewrites": {question.id: "build-heap이 왜 O(n)인가요?"},
        "dropped": [],
    })

    question.refresh_from_db()
    assert question.archived_content == "build-heap이 왜 O(n)인가요?"
    assert question.archived is True


@pytest.mark.django_db
def test_dropped_questions_leave_the_archive(conversation):
    question = add_turn(conversation, "감사합니다")

    conversation.apply_summary({"summary": "요약", "rewrites": {}, "dropped": [question.id]})

    question.refresh_from_db()
    assert question.archived is False


@pytest.mark.django_db
def test_archive_text_falls_back_to_the_original(conversation):
    """재작성이 없으면 원문을 쓴다 — 대화 이전에 쌓인 질문들이 그렇다."""
    question = add_turn(conversation, "선택 정렬이 왜 O(n^2)인가요?")

    assert question.archive_text == "선택 정렬이 왜 O(n^2)인가요?"


@pytest.mark.django_db
def test_applying_twice_does_not_pile_up(conversation):
    question = add_turn(conversation, "질문")
    result = {"summary": "요약", "rewrites": {question.id: "다시 쓴 질문입니다"}, "dropped": []}

    conversation.apply_summary(result)
    conversation.apply_summary(result)

    question.refresh_from_db()
    assert question.archived_content == "다시 쓴 질문입니다"


# ── 아카이브 노출 ────────────────────────────────────────────

@pytest.mark.django_db
def test_past_questions_show_the_rewritten_text(auth_client, offering, user, enrollment):
    """후배가 보는 건 재작성문이어야 한다."""
    past = _past_offering(offering)
    conversation = Conversation.for_moment(user, past, week=5)
    question = Question.objects.create(class_offering=past, author=user,
                                       conversation=conversation, week=5,
                                       content="그럼 왜 O(n)이야?")
    Answer.objects.create(question=question, content="등비급수로 수렴합니다.")
    conversation.apply_summary({
        "summary": "요약", "rewrites": {question.id: "build-heap이 왜 O(n)인가요?"},
        "dropped": [],
    })

    rows = auth_client.get(f"/api/classes/{past.id}/related-questions?week=5").json()["results"]

    assert [row["content"] for row in rows] == ["build-heap이 왜 O(n)인가요?"]


@pytest.mark.django_db
def test_dropped_questions_do_not_reach_the_archive(auth_client, offering, user, enrollment):
    past = _past_offering(offering)
    conversation = Conversation.for_moment(user, past, week=5)
    kept = Question.objects.create(class_offering=past, author=user,
                                   conversation=conversation, week=5, content="쓸모 있는 질문")
    Answer.objects.create(question=kept, content="답변")
    trivial = Question.objects.create(class_offering=past, author=user,
                                      conversation=conversation, week=5, content="감사합니다")
    Answer.objects.create(question=trivial, content="답변")
    conversation.apply_summary({
        "summary": "요약", "rewrites": {kept.id: "쓸모 있는 질문입니다"},
        "dropped": [trivial.id],
    })

    rows = auth_client.get(f"/api/classes/{past.id}/related-questions?week=5").json()["results"]

    assert [row["content"] for row in rows] == ["쓸모 있는 질문입니다"]


@pytest.mark.django_db
def test_questions_from_before_conversations_still_show(auth_client, offering, user, enrollment):
    """대화 기능 이전에 쌓인 질문은 재작성이 없어도 그대로 보여야 한다."""
    past = _past_offering(offering)
    question = Question.objects.create(class_offering=past, author=user, week=5,
                                       content="옛날 질문")
    Answer.objects.create(question=question, content="옛날 답변")

    rows = auth_client.get(f"/api/classes/{past.id}/related-questions?week=5").json()["results"]

    assert [row["content"] for row in rows] == ["옛날 질문"]


def _past_offering(offering):
    """같은 계보의 지난 학기 개설 — related-questions가 열어주는 대상."""
    from classes.models import ClassOffering

    return ClassOffering.objects.create(
        year=offering.year - 1, semester=offering.semester,
        course_code=offering.course_code, section=offering.section,
        dept=offering.dept, name=offering.name, professor=offering.professor,
        schedule=offering.schedule,
    )
