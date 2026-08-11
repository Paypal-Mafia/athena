"""이번 주차에서 근거를 못 찾으면 다른 주차를 뒤진다.

**평소에는 돌지 않는다.** 16주 자료를 전부 캐시 접두사에 넣으면 토큰이 터지고,
주차를 골라 넣으면 캐시가 죽는다. 이미 실패한 뒤에만 도는 칸이라 평시 비용
증가가 0이다 — 이 순서가 이 설계의 전부이므로 테스트가 지킨다.
"""
from unittest.mock import patch

from django.test import SimpleTestCase

from qna.services import answer as answer_service


class FakeOffering:
    name = "자료구조"
    professor = "김교수"
    dept = "컴퓨터공학과"


class FakeMaterial:
    def __init__(self, week, pages):
        self.week = week
        self._pages = pages

    def layout_map(self):
        return self._pages

    def page_map(self):
        return self._pages


THIS_WEEK = {1: "우선순위 큐 ADT", 2: "선택정렬과 삽입정렬"}
OTHER = [FakeMaterial(3, {12: "상향식 힙생성은 O(n) 시간에 끝난다"})]


def draft(content, page=0, quote="", week=None):
    return {"content": content, "evidence_page": page, "evidence_quote": quote,
            "evidence_week": week}


class CrossWeekTests(SimpleTestCase):
    def setUp(self):
        patcher = patch.object(answer_service, "check_credentials", return_value=None)
        patcher.start()
        self.addCleanup(patcher.stop)
        models = patch.object(answer_service, "cascade_models", return_value=["m"])
        models.start()
        self.addCleanup(models.stop)

    def test_이번_주차로_답이_되면_다른_주차를_안_뒤진다(self):
        # 평시 비용 증가 0이 이 설계의 전제다
        with patch.object(answer_service, "_ask_once",
                          return_value=draft("답", 1, "우선순위 큐 ADT")) as ask, \
             patch.object(answer_service, "search_pages") as search:
            result = answer_service.generate_answer(
                FakeOffering(), "큐가 뭐야", 5, THIS_WEEK,
                cross_materials=OTHER, allow_web=False)

        search.assert_not_called()
        self.assertEqual(result["evidence_page"], 1)
        self.assertIsNone(result["evidence_week"])
        self.assertGreaterEqual(ask.call_count, 1)

    def test_이번_주차에서_실패하면_다른_주차를_뒤진다(self):
        drafts = [draft("모르겠습니다"), draft("O(n)입니다", 12,
                                            "상향식 힙생성은 O(n) 시간에 끝난다", 3)]

        with patch.object(answer_service, "_ask_once", side_effect=drafts):
            result = answer_service.generate_answer(
                FakeOffering(), "상향식 힙생성이 왜 O(n)이야", 5, THIS_WEEK,
                cross_materials=OTHER, allow_web=False)

        self.assertEqual(result["evidence_week"], 3)
        self.assertEqual(result["evidence_page"], 12)
        self.assertEqual(result["source"], answer_service.SOURCE_MATERIAL)

    def test_다른_주차에서도_근거가_없으면_그_답을_안_쓴다(self):
        # 인용문이 그 페이지에서 안 찾아지면 지어낸 것이다. 웹으로 넘긴다
        drafts = [draft("모르겠습니다"), draft("아무말", 12, "자료에 없는 문장", 3)]

        with patch.object(answer_service, "_ask_once", side_effect=drafts):
            result = answer_service.generate_answer(
                FakeOffering(), "뭐야", 5, THIS_WEEK,
                cross_materials=OTHER, allow_web=False)

        self.assertIsNone(result["evidence_page"])
        self.assertIsNone(result["evidence_week"])

    def test_이미_실패한_주차는_다시_안_넣는다(self):
        with patch.object(answer_service, "_ask_once", return_value=draft("모르겠습니다")), \
             patch.object(answer_service, "search_pages", return_value=[]) as search:
            answer_service.generate_answer(FakeOffering(), "뭐야", 5, THIS_WEEK,
                                           cross_materials=OTHER, allow_web=False)

        self.assertEqual(search.call_args.kwargs["exclude_week"], 5)

    def test_다른_주차_자료가_없으면_칸을_건너뛴다(self):
        with patch.object(answer_service, "_ask_once", return_value=draft("모르겠습니다")), \
             patch.object(answer_service, "search_pages") as search:
            answer_service.generate_answer(FakeOffering(), "뭐야", 5, THIS_WEEK,
                                           cross_materials=[], allow_web=False)

        search.assert_not_called()

    def test_크로스위크가_웹보다_먼저다(self):
        # 순서가 바뀌면 자료에 있는 답을 웹에서 가져오게 된다 — 시험은 자료에서 나온다
        drafts = [draft("모르겠습니다"), draft("O(n)입니다", 12,
                                            "상향식 힙생성은 O(n) 시간에 끝난다", 3)]

        with patch.object(answer_service, "_ask_once", side_effect=drafts), \
             patch.object(answer_service, "_web_answer") as web:
            answer_service.generate_answer(FakeOffering(), "힙생성", 5, THIS_WEEK,
                                           cross_materials=OTHER, allow_web=True)

        web.assert_not_called()


class ResponseSchemaTests(SimpleTestCase):
    def test_스키마가_evidence_week를_낼_수_있게_열어둔다(self):
        # 구조화 출력은 스키마에 없는 키를 모델이 낼 수 없게 막는다. 여기가
        # 닫혀 있으면 _accept_cross가 영원히 False라, 테스트는 다 통과하는데
        # 크로스위크가 실전에서 한 번도 성립하지 않는다.
        props = answer_service.RESPONSE_SCHEMA["properties"]

        self.assertIn("evidence_week", props)

    def test_모든_속성이_required다(self):
        # strict 모드 제공자(mercury·openai_chat)는 json_schema를 "strict": True로
        # 보내고, 그 모드는 properties의 모든 키가 required에 있을 것을 요구한다.
        # 하나라도 빠지면 요청이 400이라 캐스케이드 전체가 죽는다 — 크로스위크만의
        # 문제가 아니다. "평소에는 채울 값이 없다"는 evidence_page가 이미 쓰는
        # 관례("없으면 0")로 푼다.
        schema = answer_service.RESPONSE_SCHEMA

        self.assertEqual(set(schema["required"]), set(schema["properties"]))

    def test_evidence_week가_0이면_이번_주차로_접는다(self):
        # required가 된 대가로 평소 경로에서도 모델이 값을 채운다. 0("이번 주차")이
        # None으로 접히지 않으면 serializer가 0주차를 표시하고 _accept_cross가
        # 0주차 근거를 찾으려 든다.
        with patch.object(answer_service, "_call_model",
                          return_value='{"answer": "그렇습니다.", "evidence_page": 2,'
                                       ' "evidence_quote": "본문", "evidence_week": 0}'):
            draft_ = answer_service._ask_once(FakeOffering(), "질문", 5, THIS_WEEK, [],
                                              "gemini-flash")

        self.assertIsNone(draft_["evidence_week"])


class SplitMaterial:
    """layout 판과 plain 판이 다른 자료. 다단 슬라이드가 실제로 이렇다."""

    def __init__(self, week, layout, plain):
        self.week = week
        self._layout = layout
        self._plain = plain

    def layout_map(self):
        return self._layout

    def page_map(self):
        return self._plain


class AcceptCrossVerificationTests(SimpleTestCase):
    def test_layout_판에서_문장이_끊겨도_plain_판이_이어지면_채택한다(self):
        """hits의 text는 layout_map()이다. 다단 슬라이드에서 좌우 단이 한 줄로
        섞이면 문장이 끊긴다 — material.py 실측(성립률 100%→68%)이 이 경우다.
        검증을 layout이 아니라 page_map()(plain)으로 해야 이런 케이스가 산다.
        """
        quote = "상향식 힙생성은 O(n) 시간에 끝난다"
        # "다른열의값"은 다단 슬라이드에서 옆 열 텍스트가 끼어든 것을 흉내낸다.
        material = SplitMaterial(
            3,
            layout={12: "상향식 힙생성은 다른열의값 O(n) 시간에 끝난다"},
            plain={12: quote},
        )
        hits = [{"week": 3, "page": 12, "text": material.layout_map()[12], "score": 1.0}]
        draft_ = {"content": "O(n)입니다", "evidence_page": 12,
                  "evidence_quote": quote, "evidence_week": 3}

        # 고치기 전 코드라면 hits의 text(layout)로 검증해 여기서 거절됐다.
        self.assertEqual(answer_service.locate_evidence(hits[0]["text"], quote), [])

        self.assertTrue(answer_service._accept_cross(draft_, hits, [material]))

    def test_실어_보내지_않은_페이지를_가리키면_주차_자료가_맞아도_거절한다(self):
        """hits에 없는 (week, page)를 가리키면 지어낸 것이다."""
        material = SplitMaterial(3, layout={12: "본문"}, plain={12: "본문"})
        hits = [{"week": 3, "page": 12, "text": "본문", "score": 1.0}]
        draft_ = {"content": "답", "evidence_page": 99,
                  "evidence_quote": "본문", "evidence_week": 3}

        self.assertFalse(answer_service._accept_cross(draft_, hits, [material]))

    def test_해당_주차_자료를_못_찾으면_거절한다(self):
        hits = [{"week": 3, "page": 12, "text": "본문", "score": 1.0}]
        draft_ = {"content": "답", "evidence_page": 12,
                  "evidence_quote": "본문", "evidence_week": 3}

        self.assertFalse(answer_service._accept_cross(draft_, hits, []))


class CrossPromptLayerTests(SimpleTestCase):
    def test_질문에_질문_이라는_글자가_있어도_프롬프트가_망가지지_않는다(self):
        # 예전에는 rpartition("질문: ")으로 문자열을 갈라 끼웠다. 학생이
        # "질문: 이거 뭐야"라고 쓰면 마지막 출현이 질문 안쪽이라 크로스위크
        # 블록이 질문 한복판에 박혔다.
        prompt = answer_service.build_prompt(
            FakeOffering(), "질문: 이게 뭐야", 5, THIS_WEEK,
            cross=[{"week": 3, "page": 12, "text": "상향식 힙생성은 O(n)"}])

        self.assertTrue(prompt.rstrip().endswith("질문: 이게 뭐야"))
        self.assertIn("상향식 힙생성은 O(n)", prompt)

    def test_cross_층은_anchor와_history_사이에_있다(self):
        names = [name for name, _ in
                 answer_service.prompt_layers(FakeOffering(), "왜?", 5, THIS_WEEK,
                                              cross=[{"week": 3, "page": 12, "text": "x"}])]

        self.assertEqual(names.index("cross"), names.index("anchor") + 1)
        self.assertLess(names.index("cross"), names.index("history"))

    def test_cross가_없으면_층이_비어있다(self):
        prompt_without = answer_service.build_prompt(FakeOffering(), "왜?", 5, THIS_WEEK)
        prompt_with_empty = answer_service.build_prompt(FakeOffering(), "왜?", 5,
                                                         THIS_WEEK, cross=[])

        self.assertEqual(prompt_without, prompt_with_empty)

    def test_cross는_캐시_대상이_아니다(self):
        self.assertNotIn("cross", answer_service.CACHEABLE_LAYERS)
