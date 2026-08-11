"""가리킨 자리를 프롬프트에 싣는다 — 캐시 접두사는 건드리지 않고.

앵커를 week 층에 넣으면 질문마다 접두사가 달라져 프롬프트 캐시가 통째로 죽는다.
그 손해는 조용히 나고, 나중에 알면 비싸다. 그래서 테스트가 지킨다.
"""
from django.test import SimpleTestCase

from qna.services.answer import (
    CACHEABLE_LAYERS, build_prompt, cacheable_prefix, prompt_layers,
)


class FakeOffering:
    name = "자료구조"
    professor = "김교수"
    dept = "컴퓨터공학과"


ANCHOR = {"week": 5, "page": 3, "u": 0.4, "v": 0.3,
          "text": "우선순위 큐는 (키, 원소) 쌍으로 항목을 저장하는 ADT이다"}
PAGES = {1: "우선순위 큐 ADT", 2: "힙 순서 성질"}


class AnchorLayerTests(SimpleTestCase):
    def test_앵커_층이_week와_history_사이에_있다(self):
        names = [name for name, _ in
                 prompt_layers(FakeOffering(), "왜?", 5, PAGES, anchor=ANCHOR)]

        self.assertEqual(names.index("anchor"), names.index("week") + 1)
        self.assertLess(names.index("anchor"), names.index("history"))

    def test_앵커_텍스트가_프롬프트에_실린다(self):
        prompt = build_prompt(FakeOffering(), "이거 왜 이래?", 5, PAGES, anchor=ANCHOR)

        self.assertIn("우선순위 큐는 (키, 원소) 쌍으로", prompt)

    def test_지시대명사를_어디에_연결할지_모델에게_말한다(self):
        # 텍스트만 던지면 모델은 그것이 인용인지 질문인지 모른다
        prompt = build_prompt(FakeOffering(), "이거 왜 이래?", 5, PAGES, anchor=ANCHOR)

        self.assertIn("가리키", prompt)

    def test_앵커가_없으면_층이_비어_있다(self):
        prompt_without = build_prompt(FakeOffering(), "왜?", 5, PAGES)
        prompt_with_empty = build_prompt(FakeOffering(), "왜?", 5, PAGES,
                                         anchor={**ANCHOR, "text": "  "})

        self.assertEqual(prompt_without, prompt_with_empty)

    def test_앵커는_캐시_대상이_아니다(self):
        self.assertNotIn("anchor", CACHEABLE_LAYERS)

    def test_앵커가_있어도_캐시_접두사는_글자까지_같다(self):
        # 이게 깨지면 캐시 적중률이 0이 되고, 그 손해는 화면에 안 보인다
        before = cacheable_prefix(FakeOffering(), 5, PAGES)

        build_prompt(FakeOffering(), "이거 왜?", 5, PAGES, anchor=ANCHOR)

        self.assertEqual(cacheable_prefix(FakeOffering(), 5, PAGES), before)
        self.assertNotIn("우선순위 큐는 (키, 원소)", before)
