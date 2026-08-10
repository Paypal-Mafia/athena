"""아카이브를 페이지가 아니라 개념으로 묶는다.

지금 아카이브의 차별점 문장은 "이 주차 이 페이지에서 이런 질문을 많이 했어요"인데,
페이지 번호는 교수가 슬라이드를 몇 장 끼우면 통째로 어긋난다. 개념으로 묶으면
학기·판본·교수를 건너뛴다.
"""
import json

import pytest
from qna.models import Question
from qna.services import concepts

PAGES = {1: "힙(heap)은 완전이진트리다.", 2: "힙 순서 속성: key(v) ≥ key(parent(v))"}


def ask(user, offering, text, week=6):
    return Question.objects.create(class_offering=offering, author=user,
                                   week=week, content=text)


def reply(monkeypatch, payload):
    monkeypatch.setattr(concepts, "_call_model",
                        lambda prompt: json.dumps(payload, ensure_ascii=False))


@pytest.fixture
def keyed(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")


def test_질문을_개념별로_묶는다(user, offering, monkeypatch, keyed):
    first = ask(user, offering, "힙이 완전이진트리인 이유가 뭔가요?")
    second = ask(user, offering, "힙 순서 속성이 무슨 뜻인가요?")
    reply(monkeypatch, {"concepts": [
        {"name": "완전이진트리", "questions": [0]},
        {"name": "힙 순서 속성", "questions": [1]},
    ]})

    result = concepts.group_by_concept(offering, 6, PAGES, [first, second])

    assert result["concepts"] == [
        {"name": "완전이진트리", "question_ids": [first.id]},
        {"name": "힙 순서 속성", "question_ids": [second.id]},
    ]
    assert result["untagged"] == []


def test_없는_질문_번호는_무시한다(user, offering, monkeypatch, keyed):
    # 엉뚱한 질문에 개념을 붙이면 빈도 신호가 거짓말을 한다
    only = ask(user, offering, "힙이 뭔가요?")
    reply(monkeypatch, {"concepts": [{"name": "힙", "questions": [0, 7, -1]}]})

    result = concepts.group_by_concept(offering, 6, PAGES, [only])

    assert result["concepts"] == [{"name": "힙", "question_ids": [only.id]}]


def test_한_질문이_두_개념에_들어가면_처음_것만_센다(user, offering, monkeypatch, keyed):
    # 아카이브의 힘은 "이 개념에서 몇 명이 막혔나"인데, 겹쳐 세면 그 수가 부푼다
    only = ask(user, offering, "힙 순서 속성이 뭔가요?")
    reply(monkeypatch, {"concepts": [
        {"name": "힙 순서 속성", "questions": [0]},
        {"name": "완전이진트리", "questions": [0]},
    ]})

    result = concepts.group_by_concept(offering, 6, PAGES, [only])

    assert result["concepts"] == [{"name": "힙 순서 속성", "question_ids": [only.id]}]


def test_이름이_빈_개념은_버린다(user, offering, monkeypatch, keyed):
    only = ask(user, offering, "힙이 뭔가요?")
    reply(monkeypatch, {"concepts": [{"name": "   ", "questions": [0]}]})

    result = concepts.group_by_concept(offering, 6, PAGES, [only])

    assert result["concepts"] == []
    assert result["untagged"] == [only.id]


def test_어느_개념에도_안_들어간_질문은_따로_남긴다(user, offering, monkeypatch, keyed):
    tagged = ask(user, offering, "힙이 뭔가요?")
    loose = ask(user, offering, "시험 범위가 어디까지인가요?")
    reply(monkeypatch, {"concepts": [{"name": "힙", "questions": [0]}]})

    result = concepts.group_by_concept(offering, 6, PAGES, [tagged, loose])

    assert result["untagged"] == [loose.id]


def test_키가_없으면_부르지_않는다(user, offering, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    only = ask(user, offering, "힙이 뭔가요?")

    assert concepts.group_by_concept(offering, 6, PAGES, [only]) is None


def test_모델이_터지면_None을_돌려준다(user, offering, monkeypatch, keyed):
    only = ask(user, offering, "힙이 뭔가요?")
    monkeypatch.setattr(concepts, "_call_model",
                        lambda prompt: (_ for _ in ()).throw(RuntimeError("boom")))

    assert concepts.group_by_concept(offering, 6, PAGES, [only]) is None


def test_프롬프트는_아카이브용_질문을_쓴다(user, offering, monkeypatch, keyed):
    # 개념 태깅은 아카이브를 위한 것이다. "그럼 왜 O(n)이야?"를 그대로 넣으면
    # 모델이 무슨 개념인지 알 수 없다 — 재작성된 판을 넣어야 한다.
    only = ask(user, offering, "그럼 왜 O(n)이야?")
    only.archived_content = "build-heap이 왜 O(n)인가요?"
    only.save()

    prompt = concepts.build_prompt(offering, 6, PAGES, [only])

    assert "build-heap이 왜 O(n)인가요?" in prompt
    assert "그럼 왜 O(n)이야?" not in prompt
