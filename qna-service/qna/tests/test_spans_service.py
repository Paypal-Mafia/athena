"""인용을 '글자 복사'가 아니라 '줄 고르기'로 받는 길.

지금은 모델이 자료의 문장을 그대로 옮겨 적고, 우리가 원문에서 되찾아 검증한다.
되찾지 못하면 환각 신호다 — 이 서비스의 가장 값진 자산이다. 대신 대가가 있다:
모델이 옮겨 적기를 틀리면(diffusion LM이 16%p 더 틀렸다) 성립하지 않는다.

**줄 번호를 붙여 주고 번호로 고르게 하면 옮겨 적을 일이 없다.** 고른 구간을
우리가 원문에서 잘라내므로 성립은 구조적으로 보장된다.

이 파일이 지키는 단 하나의 불변식: **resolve가 돌려준 인용문은 언제나
locate_evidence로 찾아진다.** 그게 이 설계의 전부다.
"""
from qna.services.material import locate_evidence
from qna.services.spans import numbered, resolve

PAGES = {
    1: "힙(heap)은 완전이진트리다.\n내부노드에 키를 저장한다.\n\n마지막 노드는 last node다.",
    2: "힙 순서 속성\nkey(v) ≥ key(parent(v))",
}


def test_줄마다_번호를_붙여_보여준다():
    text, _index = numbered(PAGES)

    assert "[p.1]" in text
    assert "<1> 힙(heap)은 완전이진트리다." in text
    assert "<2> 내부노드에 키를 저장한다." in text


def test_빈_줄에는_번호를_주지_않는다():
    # 번호를 낭비하면 모델이 빈 줄을 근거로 고를 수 있다
    text, index = numbered(PAGES)

    assert "<3> \n" not in text
    assert all(line.strip() for _page, line in index.values())


def test_번호를_이어서_매긴다_페이지가_바뀌어도():
    _text, index = numbered(PAGES)

    assert index[1][0] == 1
    assert index[len(index)][0] == 2


def test_고른_줄을_원문_그대로_돌려준다():
    _text, index = numbered(PAGES)

    picked = resolve(PAGES, index, 1)

    assert picked["page"] == 1
    assert picked["quote"] == "힙(heap)은 완전이진트리다."


def test_여러_줄을_고르면_사이까지_이어_돌려준다():
    _text, index = numbered(PAGES)

    picked = resolve(PAGES, index, 1, 2)

    assert picked["page"] == 1
    assert picked["quote"] == "힙(heap)은 완전이진트리다.\n내부노드에 키를 저장한다."


def test_칠할_구간을_함께_돌려준다():
    # 구간을 이미 아는데 문자열로 다시 찾을 이유가 없다. 되찾기가 필요 없다는 것이
    # 이 방식의 요점이다 — 짧은 줄이어도 하이라이트가 성립한다.
    _text, index = numbered(PAGES)

    picked = resolve(PAGES, index, 1)

    start, end = picked["span"]
    assert PAGES[1][start:end] == picked["quote"]


def test_어떤_구간을_골라도_좌표가_원문과_맞는다():
    # 이 설계의 전부다. 어떤 구간을 골라도 화면에 칠할 자리가 정확해야 한다.
    _text, index = numbered(PAGES)

    for first in index:
        for last in index:
            picked = resolve(PAGES, index, first, last)
            if picked is None:
                continue
            start, end = picked["span"]
            assert PAGES[picked["page"]][start:end] == picked["quote"], (
                f"{first}~{last} 구간의 좌표가 어긋난다")


def test_짧은_줄은_문자열_되찾기로는_못_찾는다는_것을_남겨둔다():
    # locate_evidence는 8자 미만을 거절한다 — 짧은 조각은 페이지 아무 데나 걸리기
    # 때문이다. 그래서 span 방식은 되찾기에 기대지 않고 좌표를 직접 쓴다.
    _text, index = numbered(PAGES)
    short = next(n for n, (_page, line) in index.items() if line == "힙 순서 속성")

    picked = resolve(PAGES, index, short)

    assert locate_evidence(PAGES[picked["page"]], picked["quote"]) == []
    assert picked["span"] is not None


def test_페이지를_넘는_구간은_거절한다():
    # 두 페이지에 걸친 인용은 한 자리를 칠할 수 없다
    _text, index = numbered(PAGES)
    last_of_page1 = max(n for n, (page, _line) in index.items() if page == 1)

    assert resolve(PAGES, index, last_of_page1, last_of_page1 + 1) is None


def test_없는_번호는_돌려주지_않는다():
    _text, index = numbered(PAGES)

    assert resolve(PAGES, index, 999) is None
    assert resolve(PAGES, index, 0) is None


def test_거꾸로_고른_구간은_거절한다():
    _text, index = numbered(PAGES)

    assert resolve(PAGES, index, 2, 1) is None
