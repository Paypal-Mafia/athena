"""강의자료 추출과 근거 위치 찾기.

실제 강의자료는 교수 저작물이라 레포에 넣지 않는다. 추출 테스트는 바이트로
조립한 최소 PDF를 쓰고, 근거 매칭 테스트는 PDF 없이 문자열만 다룬다.
"""
import io

from qna.services import material


# ── 추출 ────────────────────────────────────────────────────

def test_extract_pages_keys_by_one_based_page_number(make_pdf):
    pdf = io.BytesIO(make_pdf(["Priority queue ADT", "Selection sort"]))

    pages = material.extract_pages(pdf)

    assert sorted(pages) == [1, 2]
    assert "Priority queue ADT" in pages[1]
    assert "Selection sort" in pages[2]


def test_extract_pages_rejects_non_pdf():
    """PDF가 아닌 파일은 업로드 경로에서 걸러야 한다 — 조용히 빈 값을 주지 않는다."""
    import pytest

    with pytest.raises(material.MaterialError):
        material.extract_pages(io.BytesIO(b"this is not a pdf"))


# ── 근거 위치 ────────────────────────────────────────────────

PAGE = (
    "선택정렬\n"
    "선택 정렬(selection-sort)\n"
    "◼ PQ-Sort의일종\n"
    "◼ 우선순위 큐를 무순리스트로 구현\n"
    "실행시간\n"
    "◼ n회의 insertItem 작업을 사용하여\n"
    "원소들을 우선순위 큐에\n"
    "삽입하는데 O(n) 시간 소요"
)


def test_locate_evidence_finds_verbatim_quote():
    spans = material.locate_evidence(PAGE, "우선순위 큐를 무순리스트로 구현")

    assert len(spans) == 1
    start, end = spans[0]
    assert PAGE[start:end] == "우선순위 큐를 무순리스트로 구현"


def test_locate_evidence_ignores_whitespace_differences():
    """추출된 PPT 텍스트는 띄어쓰기가 깨진다("PQ-Sort의일종"). 모델은 자연스럽게
    띄어 쓰므로, 공백을 무시하고 찾지 않으면 하이라이트가 대부분 실패한다."""
    spans = material.locate_evidence(PAGE, "PQ-Sort의 일종")

    assert len(spans) == 1
    start, end = spans[0]
    assert PAGE[start:end] == "PQ-Sort의일종"


def test_locate_evidence_spans_line_breaks():
    """자료의 한 문장이 여러 줄로 쪼개져 있어도 한 구간으로 잡는다."""
    spans = material.locate_evidence(
        PAGE, "n회의 insertItem 작업을 사용하여 원소들을 우선순위 큐에 삽입하는데 O(n) 시간 소요"
    )

    assert len(spans) == 1
    start, end = spans[0]
    assert PAGE[start:end].startswith("n회의 insertItem")
    assert PAGE[start:end].endswith("시간 소요")


def test_locate_evidence_rejects_quote_absent_from_page():
    """모델이 지어낸 인용문은 찾히지 않는다 — 이게 곧 근거 없음 신호다."""
    assert material.locate_evidence(PAGE, "힙 정렬은 O(n log n)이다") == []


def test_locate_evidence_falls_back_to_fragments_when_model_merges_places():
    """모델이 떨어진 두 곳을 이어붙여 인용하는 일이 실제로 관찰됐다.
    통째로는 못 찾더라도 조각이라도 칠해야 하이라이트가 죽지 않는다."""
    merged = "선택 정렬(selection-sort)\n삽입하는데 O(n) 시간 소요"

    spans = material.locate_evidence(PAGE, merged)

    assert len(spans) == 2
    assert PAGE[spans[0][0]:spans[0][1]] == "선택 정렬(selection-sort)"
    assert PAGE[spans[1][0]:spans[1][1]] == "삽입하는데 O(n) 시간 소요"


def test_locate_evidence_ignores_too_short_quotes():
    """한두 글자짜리 인용문은 아무 데나 걸린다. 하이라이트로 의미가 없다."""
    assert material.locate_evidence(PAGE, "큐") == []


def test_locate_evidence_handles_empty_quote():
    assert material.locate_evidence(PAGE, "") == []
    assert material.locate_evidence("", "무순리스트") == []
