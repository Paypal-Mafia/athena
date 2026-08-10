"""불릿을 사이에 둔 인용문도 하이라이트한다.

기준선 측정에서 나온 실제 실패다. 모델이 p.13에서 이렇게 인용했다:

    "초기 리스트가 완전히 또는 거의 정렬된 경우 in-place insertion-sort가더 빠르다"

원문에는 두 조각 사이에 PPT 불릿 ◼이 끼어 있어서 통째 매칭이 실패했고, 분리자
목록에 불릿이 없어 조각 폴백도 못 갔다. 모델은 잘못한 게 없다 — 화면에 보이는
대로 이어 읽었을 뿐이다.
"""
from qna.services.material import locate_evidence

PAGE = ("초기 리스트가 완전히 또는 거의 정렬된 경우 ◼ in-place insertion-sort가더 빠르다 "
        "◼ 내부반복문이 O(1) 시간 소요")


def test_불릿을_사이에_둔_인용도_찾는다():
    quote = "초기 리스트가 완전히 또는 거의 정렬된 경우 in-place insertion-sort가더 빠르다"
    spans = locate_evidence(PAGE, quote)

    # 한 구간으로 잡힌다. 사이에 낀 ◼은 원래 그 자리에 있던 글머리 기호라
    # 하이라이트 안에 함께 들어가도 화면에서 어색하지 않다.
    assert len(spans) == 1
    assert PAGE[spans[0][0]:spans[0][1]] == (
        "초기 리스트가 완전히 또는 거의 정렬된 경우 ◼ in-place insertion-sort가더 빠르다")


def test_다른_모양의_불릿도_무시한다():
    page = "첫째 조각입니다 • 둘째 조각입니다 ▪ 셋째 조각입니다"
    spans = locate_evidence(page, "첫째 조각입니다 둘째 조각입니다")
    assert len(spans) == 1


def test_불릿만_남은_인용은_근거로_치지_않는다():
    """불릿을 지우고 나면 아무것도 안 남는다 — 아무 데나 걸리면 안 된다."""
    assert locate_evidence(PAGE, "◼ ◼ ◼") == []
