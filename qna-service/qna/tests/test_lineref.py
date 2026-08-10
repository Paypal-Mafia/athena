"""줄 고르기 인용의 프롬프트와 해석 — 모델을 부르지 않는다.

여기서 지키는 불변식 하나: **인용문은 언제나 원문의 연속 부분문자열이거나, 아니면
근거를 주장하지 않은 것이다.** 지어낸 번호를 고른 경우는 '근거 없음'이 아니라
'주장했지만 원문에 없음'으로 세야 한다 — 아니면 겁먹고 다 거절하는 모델이
성립률 100%를 받는 역설이 생긴다.
"""
import json

import pytest
from qna.services import lineref

PAGES = {
    3: "힙 순서 속성\nkey(v) ≥ key(parent(v))\n모든 내부노드에서 성립한다",
    4: "높이 h인 힙\nn ≥ 2^(h−1)\n즉 h ≤ log n + 1",
}


def _raw(answer="답", page=3, first=2, last=None):
    return json.dumps({"answer": answer, "evidence_page": page,
                       "evidence_first_line": first,
                       "evidence_last_line": first if last is None else last})


class FakeOffering:
    name, professor, dept = "알고리즘", "김교수", "컴퓨터공학과"


def test_자료를_줄_번호와_함께_싣는다():
    prompt = lineref.build_prompt(FakeOffering(), "힙 순서 속성이 뭐죠?", 6, PAGES)

    assert "<2> key(v) ≥ key(parent(v))" in prompt


def test_질문은_자료보다_뒤에_온다():
    # 계층 규율 — 자료가 앞에 있어야 캐시를 탄다. test_prompt_layers와 같은 선이다.
    prompt = lineref.build_prompt(FakeOffering(), "힙이 뭐죠?", 6, PAGES)

    assert prompt.index("key(parent(v))") < prompt.index("힙이 뭐죠?")


def test_고른_구간을_원문에서_잘라_인용문을_만든다():
    outcome = lineref.interpret(_raw(first=1, last=2), PAGES)

    assert outcome["evidence_page"] == 3
    assert outcome["evidence_quote"] == "힙 순서 속성\nkey(v) ≥ key(parent(v))"
    # 이 방식의 요점 — 인용문이 원문의 연속 구간임이 구조적으로 보장된다
    assert outcome["evidence_quote"] in PAGES[3]


def test_근거가_없다고_고르면_주장하지_않은_것으로_둔다():
    outcome = lineref.interpret(_raw(page=0, first=0), PAGES)

    assert outcome["evidence_page"] == 0
    assert outcome["evidence_quote"] == ""


@pytest.mark.parametrize("first,last", [
    (99, 99),      # 없는 번호를 지어냈다
    (3, 1),        # 거꾸로 골랐다
    (3, 4),        # 페이지를 넘어간다 (3번은 p.3, 4번은 p.4)
])
def test_고를_수_없는_구간은_주장했지만_원문에_없는_것으로_센다(first, last):
    outcome = lineref.interpret(_raw(first=first, last=last), PAGES)

    assert outcome["evidence_page"] != 0, "근거를 주장한 사실 자체는 남아야 한다"
    assert outcome["evidence_quote"], "인용문이 비면 '거절'로 위장된다"
    assert outcome["evidence_quote"] not in PAGES[3]
    assert outcome["evidence_quote"] not in PAGES[4]


def test_모델이_말한_페이지와_실제가_다르면_실제를_쓴다():
    # 화면이 칠하는 자리는 고른 줄이 있는 페이지다. 말한 페이지를 쓰면 엉뚱한 데를 칠한다.
    outcome = lineref.interpret(_raw(page=3, first=4, last=4), PAGES)

    assert outcome["evidence_page"] == 4
    assert outcome["page_mismatch"] is True


def test_페이지를_맞게_말하면_어긋남이_없다():
    outcome = lineref.interpret(_raw(page=3, first=1), PAGES)

    assert outcome["page_mismatch"] is False
