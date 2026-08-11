"""다른 주차 강의자료에서 질문과 가까운 페이지를 찾는다.

**이 모듈은 통째 교체를 전제로 한다.** 임베딩 검색은 별도 사이클에서 오고,
그때 갈아끼우는 것은 search_pages 하나뿐이다. 호출부(answer.py)는 랭킹 방식을
모르고 알 필요도 없다. 계약은 docs/superpowers/specs/2026-08-11-qna-canvas-design.md
§검색기 이음매에 있다.

왜 임베딩이 아니라 문자 n-gram인가.

- 한 학생의 한 수업 전체 텍스트가 수백 KB다. 파이썬에서 훑어도 밀리초다.
- 새 의존성 0, 벡터 저장소 0, 인덱스 갱신 0. 자료는 업로드마다 바뀌는데
  임베딩을 쓰면 그때마다 재색인이 필요하다.
- **공백 기준 토큰화는 이 텍스트에서 그냥 안 된다.** 추출된 PPT 텍스트는
  "PQ-Sort의일종"처럼 붙어 나온다(material.py의 관측 참조). 형태소 분석기를
  들이면 의존성이 늘고, 문자 n-gram은 둘 다 피하면서 붙어 있는 말도 걸린다.

재현율은 임베딩이 낫다. MVP에서 그 값을 지불할 이유가 아직 없다.
"""
import re
from collections import Counter
from math import log

# 2-gram인 이유: 한국어는 2음절에 의미가 실린다("힙생", "생성"). 1-gram은
# 아무 데나 걸리고, 3-gram은 조사 하나만 달라도 못 찾는다.
GRAM = 2

# 공백처럼 없는 셈 치는 글자. material.py의 _BULLETS와 같은 목록이다 — 추출된
# PPT에 남는 글머리 기호가 n-gram 경계를 엉뚱하게 만든다.
_IGNORABLE = re.compile(r"[\s◼◆•▪‣▶※□○◦]+")


def _flatten(text):
    """공백·불릿을 지우고 소문자로 접은 문자열."""
    return _IGNORABLE.sub("", (text or "")).lower()


def _grams(flat, size=GRAM):
    """길이 size의 문자 n-gram 집합. flat이 size보다 짧으면 빈 집합."""
    if len(flat) < size:
        return set()
    return {flat[i:i + size] for i in range(len(flat) - size + 1)}


def search_pages(materials, query, k=3, exclude_week=None):
    """다른 주차 자료에서 질문과 가장 가까운 페이지 k개.

    materials    [ClassMaterial]  이 사람이 이 수업에 올린 전부
    query        str              학생 질문 + 앵커 텍스트
    k            int              최대 개수
    exclude_week int | None       이미 실패한 주차. 다시 넣지 않는다

    → [{"week", "page", "text", "score"}] — score 내림차순, 동점은 (week, page) 순

    text는 layout_map()에서 온다. 프롬프트에 실릴 텍스트이므로 표가 표로 남아야
    한다 — 근거 판정용 page_map()과 다르다(material.py 참조).
    """
    docs = []
    for material in materials or []:
        if exclude_week is not None and material.week == exclude_week:
            continue
        for page, text in sorted(material.layout_map().items()):
            if text and text.strip():
                docs.append((material.week, int(page), text))

    if not docs:
        return []

    # "힙", "큐"처럼 1음절 자료구조 용어가 실제 질문에 그대로 나온다. 이런
    # 질문은 flat 길이가 1이라 고정 2-gram으로는 애초에 gram이 하나도 안
    # 생겨 영원히 못 찾는다. 질문 길이에 맞춰 gram 크기를 낮추고, 문서 쪽도
    # 같은 크기로 잘라야 정확히 같은 문자열끼리 비교돼 교집합이 성립한다.
    query_flat = _flatten(query)
    size = min(GRAM, len(query_flat)) or GRAM
    wanted = _grams(query_flat, size)
    if not wanted:
        return []

    docs = [(week, page, text, _grams(_flatten(text), size)) for week, page, text in docs]

    # 문서 빈도로 가중한다. 모든 페이지에 나오는 조각("이다", "하는")은 변별력이
    # 0인데, 가중하지 않으면 흔한 조각을 많이 가진 긴 페이지가 늘 이긴다.
    df = Counter(gram for _, _, _, grams in docs for gram in (wanted & grams))
    total_docs = len(docs)
    weights = {gram: log(1 + total_docs / (1 + df[gram])) for gram in wanted}
    budget = sum(weights.values()) or 1.0

    scored = []
    for week, page, text, grams in docs:
        hit = sum(weights[gram] for gram in (wanted & grams))
        if hit > 0:
            scored.append({"week": week, "page": page, "text": text,
                           "score": hit / budget})

    # 동점을 (week, page)로 깬다. 순서가 흔들리면 프롬프트가 매번 달라져
    # 재현이 안 되고, 캐시도 못 탄다.
    scored.sort(key=lambda row: (-row["score"], row["week"], row["page"]))
    return scored[:k]
