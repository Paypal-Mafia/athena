"""수업이 끝났을 때의 요약과, 아카이브에 올릴 질문 재작성.

한 번의 모델 호출로 둘을 함께 받는다. 같은 대화를 두 번 읽힐 이유가 없다.

재작성이 이 기능에서 가장 위험한 부분이다. 모델이 원 질문의 뜻을 바꿔 쓰면
후배에게 잘못된 "선배 질문"이 유산으로 남는다. 그래서 값싼 방어선을 둔다 —
진짜 판정은 2주 도그푸딩에서 사람이 한다(PRD §6).
"""
import json

import pytest

from qna.models import Answer, Conversation, Question
from qna.services import summary as summary_service


@pytest.fixture
def conversation(user, offering):
    return Conversation.for_moment(user, offering, week=5)


def add_turn(conversation, content, answer_text):
    question = Question.objects.create(
        class_offering=conversation.class_offering, author=conversation.owner,
        conversation=conversation, week=conversation.week, content=content,
    )
    Answer.objects.create(question=question, content=answer_text)
    return question


def _reply(**fields):
    payload = {
        "summary": "오늘은 선택 정렬의 시간복잡도를 다뤘습니다.",
        "questions": [
            {"original_index": 0, "rewritten": "선택 정렬이 왜 O(n^2)인가요?"},
        ],
    }
    payload.update(fields)
    return json.dumps(payload, ensure_ascii=False)


# ── 재작성 방어선 (순수 함수) ─────────────────────────────────

def test_rewrite_is_kept_when_it_reads_independently():
    assert summary_service.keep_rewrite(
        "그럼 왜 O(n)이야?", "build-heap이 왜 O(n)인가요?") is True


def test_blank_rewrite_is_dropped():
    assert summary_service.keep_rewrite("그럼 왜?", "") is False
    assert summary_service.keep_rewrite("그럼 왜?", "   ") is False


def test_too_short_rewrite_is_dropped():
    """한두 글자는 아카이브에서 아무 뜻도 못 준다."""
    assert summary_service.keep_rewrite("그럼 왜 O(n)이야?", "왜?") is False


def test_wildly_longer_rewrite_is_dropped():
    """원본보다 지나치게 길면 모델이 없던 내용을 붙인 것이다."""
    original = "그럼 왜 O(n)이야?"
    assert summary_service.keep_rewrite(original, "가" * (len(original) * 3 + 1)) is False


# ── 요약 생성 ────────────────────────────────────────────────

@pytest.mark.django_db
def test_returns_none_when_nothing_was_asked(conversation, monkeypatch):
    """질문이 없으면 요약할 것도 없다 — 모델을 부르지 않는다."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(summary_service, "_call_model",
                        lambda prompt: pytest.fail("모델을 부르면 안 된다"))

    assert summary_service.summarize(conversation) is None


@pytest.mark.django_db
def test_returns_none_without_api_key(conversation, monkeypatch):
    add_turn(conversation, "선택 정렬이 왜 O(n^2)인가요?", "removeMin 때문입니다.")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    assert summary_service.summarize(conversation) is None


@pytest.mark.django_db
def test_summary_text_comes_back(conversation, monkeypatch):
    add_turn(conversation, "선택 정렬이 왜 O(n^2)인가요?", "removeMin 때문입니다.")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(summary_service, "_call_model", lambda prompt: _reply())

    result = summary_service.summarize(conversation)

    assert result["summary"] == "오늘은 선택 정렬의 시간복잡도를 다뤘습니다."


@pytest.mark.django_db
def test_rewrites_are_paired_with_their_original_question(conversation, monkeypatch):
    first = add_turn(conversation, "선택 정렬이 왜 O(n^2)인가요?", "removeMin 때문입니다.")
    second = add_turn(conversation, "그럼 삽입 정렬은요?", "그쪽은 삽입이 O(n)입니다.")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(summary_service, "_call_model", lambda prompt: _reply(questions=[
        {"original_index": 0, "rewritten": "선택 정렬이 왜 O(n^2)인가요?"},
        {"original_index": 1, "rewritten": "삽입 정렬의 시간복잡도는 왜 O(n^2)인가요?"},
    ]))

    result = summary_service.summarize(conversation)

    assert result["rewrites"] == {
        first.id: "선택 정렬이 왜 O(n^2)인가요?",
        second.id: "삽입 정렬의 시간복잡도는 왜 O(n^2)인가요?",
    }


@pytest.mark.django_db
def test_questions_the_model_left_out_are_reported_as_dropped(conversation, monkeypatch):
    """사소하거나 중복인 질문은 아카이브에 올리지 않는다."""
    kept = add_turn(conversation, "선택 정렬이 왜 O(n^2)인가요?", "removeMin 때문입니다.")
    trivial = add_turn(conversation, "감사합니다", "도움이 되었다니 다행입니다.")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(summary_service, "_call_model", lambda prompt: _reply(questions=[
        {"original_index": 0, "rewritten": "선택 정렬이 왜 O(n^2)인가요?"},
    ]))

    result = summary_service.summarize(conversation)

    assert kept.id in result["rewrites"]
    assert trivial.id in result["dropped"]


@pytest.mark.django_db
def test_an_out_of_range_index_is_ignored(conversation, monkeypatch):
    """모델이 없는 질문을 가리키면 조용히 버린다 — 엉뚱한 질문에 덮어쓰면 안 된다."""
    add_turn(conversation, "선택 정렬이 왜 O(n^2)인가요?", "removeMin 때문입니다.")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(summary_service, "_call_model", lambda prompt: _reply(questions=[
        {"original_index": 99, "rewritten": "엉뚱한 질문"},
    ]))

    result = summary_service.summarize(conversation)

    assert result["rewrites"] == {}


@pytest.mark.django_db
def test_a_rewrite_that_fails_the_guard_is_dropped(conversation, monkeypatch):
    question = add_turn(conversation, "그럼 왜 O(n)이야?", "등비급수로 수렴하기 때문입니다.")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(summary_service, "_call_model", lambda prompt: _reply(questions=[
        {"original_index": 0, "rewritten": "가" * 200},
    ]))

    result = summary_service.summarize(conversation)

    assert result["rewrites"] == {}
    assert question.id in result["dropped"]


@pytest.mark.django_db
def test_malformed_json_becomes_none(conversation, monkeypatch):
    add_turn(conversation, "질문", "답변")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(summary_service, "_call_model", lambda prompt: "JSON이 아님")

    assert summary_service.summarize(conversation) is None


@pytest.mark.django_db
def test_model_failure_does_not_raise(conversation, monkeypatch):
    """요약이 실패해도 대화 자체는 멀쩡해야 한다."""
    add_turn(conversation, "질문", "답변")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    def explode(prompt):
        raise RuntimeError("네트워크 실패")

    monkeypatch.setattr(summary_service, "_call_model", explode)

    assert summary_service.summarize(conversation) is None
