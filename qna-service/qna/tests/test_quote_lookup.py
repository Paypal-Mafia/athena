"""선배 인용문을 내 자료에서 되찾기 — find_quote.

선배와 나는 다른 개설강좌, 곧 다른 PDF를 쓴다. 선배가 남긴 쪽 번호를 그대로
믿으면 조용히 틀리므로 번호 대신 인용문 글자로 자리를 찾는다.
"""
from qna.services.material import find_quote


def test_finds_the_page_that_actually_holds_the_quote():
    """번호가 어긋나 있어도 글자가 있는 쪽을 찾아낸다."""
    pages = {
        1: "강의 개요와 평가 방식 안내",
        2: "삽입정렬은 앞에서부터 자리를 찾아 끼워 넣는다",
        3: "퀵정렬은 피벗을 기준으로 둘로 나눈다",
    }

    found = find_quote(pages, "퀵정렬은 피벗을 기준으로 둘로 나눈다")

    assert found is not None
    page, spans = found
    assert page == 3
    assert spans and spans[0][0] == 0


def test_returns_none_when_the_quote_is_not_in_my_material():
    """못 찾으면 None. 못 찾은 것을 쪽 번호로 되돌리면 조용히 틀린다."""
    pages = {1: "강의 개요와 평가 방식 안내", 2: "삽입정렬 이야기만 있는 쪽"}

    assert find_quote(pages, "합병정렬은 반씩 쪼갠 뒤 합친다") is None


def test_ignores_broken_whitespace_the_extractor_leaves():
    """추출된 PPT 텍스트는 'PQ-Sort의일종'처럼 붙어 나온다 — 그래도 찾아야 한다."""
    pages = {1: "우선순위큐를이용한정렬은PQ-Sort의일종이다"}

    found = find_quote(pages, "우선순위 큐를 이용한 정렬은 PQ-Sort 의 일종이다")

    assert found is not None
    assert found[0] == 1


def test_prefers_the_page_with_the_longest_match():
    """여러 쪽에 걸리면 인용문이 통째로 든 쪽이 그 슬라이드다.

    짧은 조각 하나만 우연히 걸린 쪽을 고르면 엉뚱한 슬라이드로 데려간다.
    """
    pages = {
        2: "정렬 알고리즘 비교표에도 최악의 경우가 적혀 있다",
        5: "최악의 경우가 발생하는 조건은 이미 정렬된 입력이다",
    }

    found = find_quote(pages, "최악의 경우가 발생하는 조건은 이미 정렬된 입력이다")

    assert found[0] == 5


def test_empty_inputs_are_not_a_match():
    assert find_quote({}, "무엇이든") is None
    assert find_quote({1: "본문"}, "") is None
    assert find_quote({1: "본문"}, None) is None
