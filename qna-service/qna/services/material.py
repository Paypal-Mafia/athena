"""강의자료 PDF에서 텍스트를 뽑고, 답변의 근거 위치를 찾는다.

프롬프트에 자료 전문을 넣는다. 한 주차가 수천 자 규모라 검색·청킹이 필요한
크기가 아니고, 전문을 넣어야 모델이 근거 페이지를 스스로 고를 수 있다.

근거 하이라이트를 그냥 문자열 검색으로 하면 대부분 실패한다. 두 가지 이유다.
- 추출된 PPT 텍스트는 띄어쓰기가 깨진다("PQ-Sort의일종"). 모델은 자연스럽게
  띄어 쓰므로 공백을 무시하고 찾아야 한다.
- 모델이 자료의 떨어진 두 곳을 이어붙여 인용하는 일이 있다. 통째로 못 찾으면
  조각으로 쪼개 각각 찾는다.
"""
import re

from pypdf import PdfReader
from pypdf.errors import PdfReadError

# 이보다 짧은 조각은 페이지 아무 데나 걸려서 하이라이트로 의미가 없다.
MIN_FRAGMENT = 8

# 모델이 항목을 병합했을 때 되쪼개는 기준 — 개행, 쉼표, 가운뎃점, 슬래시, 넓은 공백.
_FRAGMENT_SPLIT = re.compile(r"[\n,·/]|\s{2,}")


class MaterialError(Exception):
    """자료를 읽을 수 없다. 업로드 경로가 400으로 돌려주라는 뜻이다."""


def extract_pages(file):
    """{페이지 번호(1부터): 텍스트}. 읽을 수 없으면 MaterialError."""
    try:
        reader = PdfReader(file)
        return {i: (page.extract_text() or "").strip()
                for i, page in enumerate(reader.pages, start=1)}
    except (PdfReadError, OSError, ValueError) as exc:
        raise MaterialError("PDF를 읽을 수 없습니다.") from exc


def _find_ignoring_whitespace(page_text, needle):
    """공백을 무시하고 찾아 원문 (start, end)로 되돌린다. 없으면 None."""
    kept = [(i, ch) for i, ch in enumerate(page_text) if not ch.isspace()]
    stripped = "".join(ch for _, ch in kept)
    target = re.sub(r"\s+", "", needle)
    if len(target) < MIN_FRAGMENT:
        return None
    at = stripped.find(target)
    if at < 0:
        return None
    return kept[at][0], kept[at + len(target) - 1][0] + 1


def locate_evidence(page_text, quote):
    """인용문을 칠할 (start, end) 구간 목록. 근거가 없으면 빈 목록.

    빈 목록은 "모델이 자료에 없는 것을 인용했다"는 신호이기도 하다.
    """
    if not page_text or not quote:
        return []

    whole = _find_ignoring_whitespace(page_text, quote)
    if whole:
        return [whole]

    spans = []
    for fragment in _FRAGMENT_SPLIT.split(quote):
        span = _find_ignoring_whitespace(page_text, fragment)
        if span and span not in spans:
            spans.append(span)
    return sorted(spans)
