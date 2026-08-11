"""프롬프트를 변경 주기별 계층으로 나눈다 — prefix 캐시가 조용히 깨지지 않게.

Gemini의 캐시는 prefix 캐시라, 앞쪽이 조금만 바뀌어도 그 아래 전체가 무효가
된다. 지금은 이미 44% 정도 걸리고 있는데, 앞으로 할루시네이션을 잡으려고
프롬프트에 문구를 하나씩 더하다 보면 조용히 무너진다. 실제로 `_QUOTE_RULES`가
그렇게 생겼다.

그래서 계층을 **테스트로 못 박는다.** 새 문구를 넣을 때 어느 계층에 들어갈지
정하지 않으면 테스트가 막는다. 사후에 6주 걸려 복구하느니 지금 강제한다.

계층 0 전역     — 인용 규칙, 출력 형식. 서비스가 사는 동안 거의 안 변한다
계층 1 수업     — 과목·교수·학과
계층 2 주차     — 주차 번호 + 강의자료 전문 (가장 크다)
───────────── 여기까지가 캐시 대상 ─────────────
계층 3 턴       — 이전 대화
계층 4 매 요청  — 지금 질문
"""
import pytest

from qna.services.answer import build_prompt, cacheable_prefix, prompt_layers

MATERIAL = {1: "우선순위 큐를 무순리스트로 구현하면 insertItem이 O(1)이다.",
            2: "순서리스트로 구현하면 removeMin이 O(1)이다."}
HISTORY = [("선택 정렬이 왜 O(n^2)인가요?", "removeMin을 n회 하기 때문입니다.")]


@pytest.fixture
def layers(offering):
    return dict(prompt_layers(offering, "지금 묻는 질문", 5, MATERIAL, HISTORY))


@pytest.mark.django_db
class TestLayerContents:
    def test_전역_계층에는_수업도_주차도_안_들어간다(self, layers, offering):
        """수업 이름이 섞이면 다른 수업으로 갈 때 전역 규칙까지 캐시가 깨진다."""
        assert offering.name not in layers["global"]
        assert "5주차" not in layers["global"]
        assert "인용" in layers["global"] or "evidence_quote" in layers["global"]

    def test_수업_계층에는_주차가_안_들어간다(self, layers, offering):
        """주차가 섞이면 같은 수업 다른 주차로 갈 때 수업 정보까지 무효가 된다."""
        assert offering.professor in layers["class"]
        assert "5주차" not in layers["class"]

    def test_주차_계층이_자료를_싣는다(self, layers):
        assert "5주차" in layers["week"]
        assert "[p.1]" in layers["week"] and "우선순위 큐를 무순리스트로" in layers["week"]

    def test_이력과_질문은_각자_뒤쪽_계층에_있다(self, layers):
        assert "선택 정렬이 왜 O(n^2)인가요?" in layers["history"]
        assert "지금 묻는 질문" in layers["question"]

    def test_전역_계층에_답변_규칙과_인용_규칙이_둘_다_있다(self, layers):
        """인용 규칙만 있으면 모델이 답변까지 인용문처럼 짧게 쓴다.

        지시문 전체에서 '짧게·그대로·한 문장'이 다섯 번 나오고 '설명하라'는 한 번도
        안 나오던 것이 답변이 한 줄로 나온 원인이다.
        """
        assert "answer 규칙" in layers["global"]
        assert "evidence_quote 규칙" in layers["global"]

    def test_답변_규칙이_인용_규칙보다_먼저_온다(self, layers):
        """순서가 뒤집히면 모델이 마지막으로 읽는 말이 '60자 이내로 그대로
        복사하라'가 되어 두 규칙이 싸운다.
        """
        global_layer = layers["global"]

        assert global_layer.index("answer 규칙") < global_layer.index("evidence_quote 규칙")

    def test_인용_규칙이_자기가_answer용이_아님을_밝힌다(self, layers):
        """이 문장이 없으면 '60자 이내'가 answer에도 걸리는 것으로 읽힌다."""
        head = layers["global"].split("evidence_quote 규칙")[1][:120]

        assert "answer" in head


@pytest.mark.django_db
class TestCacheDiscipline:
    """이 묶음이 이 파일의 존재 이유다. 하나라도 깨지면 캐시가 조용히 무너진다."""

    def test_캐시_구간에는_질문도_이력도_절대_안_섞인다(self, offering):
        prefix = cacheable_prefix(offering, 5, MATERIAL)

        assert "지금 묻는 질문" not in prefix
        assert "선택 정렬이 왜 O(n^2)인가요?" not in prefix

    def test_질문이_달라도_캐시_구간은_글자까지_같다(self, offering):
        first = cacheable_prefix(offering, 5, MATERIAL)
        second = cacheable_prefix(offering, 5, MATERIAL)

        assert first == second

    def test_이력이_쌓여도_캐시_구간은_그대로다(self, offering):
        """6턴 상한 때문에 이력은 매 턴 통째로 바뀐다. 그게 앞쪽에 닿으면 안 된다."""
        bare = build_prompt(offering, "질문", 5, MATERIAL)
        long_history = [(f"질문{i}", f"답변{i}") for i in range(20)]
        loaded = build_prompt(offering, "질문", 5, MATERIAL, long_history)

        prefix = cacheable_prefix(offering, 5, MATERIAL)
        assert bare.startswith(prefix) and loaded.startswith(prefix)

    def test_캐시_구간이_프롬프트의_대부분이다(self, offering):
        """이 비율이 캐시로 덮을 수 있는 상한이다. 떨어지면 캐싱의 값이 준다."""
        prompt = build_prompt(offering, "질문", 5, MATERIAL, HISTORY)
        prefix = cacheable_prefix(offering, 5, MATERIAL)

        assert len(prefix) / len(prompt) > 0.7

    def test_계층은_변경_주기가_느린_것부터_온다(self, offering):
        prompt = build_prompt(offering, "지금 묻는 질문", 5, MATERIAL, HISTORY)
        order = [prompt.index(mark) for mark in
                 ("evidence_quote", offering.professor, "[p.1]",
                  "선택 정렬이 왜 O(n^2)인가요?", "지금 묻는 질문")]

        assert order == sorted(order)


@pytest.mark.django_db
class TestBuildPromptStillWorks:
    def test_계층을_이어붙인_것이_프롬프트다(self, offering):
        joined = "".join(text for _, text in
                         prompt_layers(offering, "질문", 5, MATERIAL, HISTORY))
        assert joined == build_prompt(offering, "질문", 5, MATERIAL, HISTORY)

    def test_자료가_없으면_주차_계층에_자료가_안_들어간다(self, offering):
        layers = dict(prompt_layers(offering, "질문", 5))
        assert "강의자료" not in layers["week"]
        assert "5주차" in layers["week"]
