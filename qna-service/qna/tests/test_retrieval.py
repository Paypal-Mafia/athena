"""다른 주차 자료에서 질문과 가까운 페이지를 찾는다.

이 테스트는 **계약만** 검증한다. 구현이 키워드든 임베딩이든 같은 테스트가
돌아야 교체가 안전하다 — 그것이 이 모듈을 따로 둔 이유다.
"""
from django.test import SimpleTestCase

from qna.services.retrieval import search_pages


class FakeMaterial:
    """layout_map()과 week만 있으면 된다 — search_pages가 그 둘만 본다."""

    def __init__(self, week, pages):
        self.week = week
        self._pages = pages

    def layout_map(self):
        return self._pages


MATERIALS = [
    FakeMaterial(3, {
        1: "힙은 완전이진트리이고 힙순서 성질을 만족한다",
        2: "상향식 힙생성은 O(n) 시간에 끝난다",
    }),
    FakeMaterial(5, {
        1: "우선순위 큐는 키와 원소 쌍을 저장하는 ADT이다",
        2: "선택정렬과 삽입정렬은 PQ정렬의 특수한 경우다",
    }),
    FakeMaterial(6, {1: ""}),   # 빈 페이지
]


class SearchPagesTests(SimpleTestCase):
    def test_질문과_가까운_페이지를_먼저_준다(self):
        hits = search_pages(MATERIALS, "상향식 힙생성이 왜 O(n)이야", k=2)

        self.assertEqual((hits[0]["week"], hits[0]["page"]), (3, 2))

    def test_계약한_모양으로_돌려준다(self):
        # 호출부는 랭킹 방식을 모른다. 이 모양만 안다
        hit = search_pages(MATERIALS, "힙정렬", k=1)[0]

        self.assertEqual(set(hit), {"week", "page", "text", "score"})
        self.assertIsInstance(hit["score"], float)

    def test_점수_내림차순이다(self):
        hits = search_pages(MATERIALS, "힙 우선순위 큐 정렬", k=5)

        self.assertEqual([h["score"] for h in hits],
                         sorted((h["score"] for h in hits), reverse=True))

    def test_k개를_넘지_않는다(self):
        self.assertLessEqual(len(search_pages(MATERIALS, "힙 정렬 큐", k=2)), 2)

    def test_이미_실패한_주차는_빼고_찾는다(self):
        # 5주차로 답하다 실패해서 여기 온 것이다. 같은 자료를 다시 넣으면 낭비다
        hits = search_pages(MATERIALS, "우선순위 큐가 뭐야", k=5, exclude_week=5)

        self.assertNotIn(5, [hit["week"] for hit in hits])

    def test_빈_페이지는_후보가_아니다(self):
        hits = search_pages(MATERIALS, "아무거나", k=10)

        self.assertTrue(all(hit["text"] for hit in hits))

    def test_걸리는_게_없으면_빈_목록이다(self):
        # 여기서 아무거나 돌려주면 모델에게 관계없는 자료를 근거라고 들이민다
        self.assertEqual(search_pages(MATERIALS, "zzzqqqxxx 뷁뷁뷁", k=3), [])

    def test_자료가_없으면_빈_목록이다(self):
        self.assertEqual(search_pages([], "힙", k=3), [])

    def test_질문이_비면_빈_목록이다(self):
        self.assertEqual(search_pages(MATERIALS, "   ", k=3), [])

    def test_한_글자_질문은_빈_목록이다(self):
        # 2-gram은 두 글자가 있어야 만들어진다. 실전에서는 query가 "질문 + 앵커
        # 텍스트"이고 앵커가 20자 이상(anchorText.js의 MIN_ANCHOR)이라 여기 걸릴
        # 일이 거의 없다. 걸리더라도 빈손이 옳다 — 한 글자로 고른 페이지는
        # 근거가 아니라 소음이고, 호출부는 웹 검색으로 넘어간다.
        self.assertEqual(search_pages(MATERIALS, "힙", k=3), [])

    def test_동점은_주차_페이지_순으로_고정된다(self):
        # 순서가 흔들리면 프롬프트가 매번 달라져 재현이 안 된다
        same = [FakeMaterial(2, {1: "같은 글", 2: "같은 글"}),
                FakeMaterial(1, {1: "같은 글"})]

        hits = search_pages(same, "같은 글", k=3)

        self.assertEqual([(h["week"], h["page"]) for h in hits], [(1, 1), (2, 1), (2, 2)])
