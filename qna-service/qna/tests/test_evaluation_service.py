"""평가 지표 채점 — 이 잣대가 캐싱·멀티모달·모델 교체의 판정 기준이 된다.

잣대 자체가 틀리면 그 위의 모든 비교가 무의미하므로, 경계를 촘촘히 박아둔다.
"""
import pytest

from qna.services.evaluation import (aggregate, build_judge_prompt,
                                     judge_completeness, score_case)

PAGES = {
    3: "완전이진트리에서 힙의 높이는 log n 이하이다. 마지막 레벨만 오른쪽이 빌 수 있다.",
    4: "상향식 힙 생성은 O(n) 시간에 끝난다.",
}


def case(**overrides):
    base = {"id": "w6-q01", "week": 6, "kind": "general",
            "question": "힙의 높이가 왜 log n인가요?", "expect_pages": [3]}
    return {**base, **overrides}


def outcome(**overrides):
    base = {"answer": "완전이진트리라서 그렇습니다.", "evidence_page": 3,
            "evidence_quote": "힙의 높이는 log n 이하이다", "latency_ms": 2000}
    return {**base, **overrides}


class TestGrounding:
    """근거 성립 — 정답지가 필요 없는 유일한 지표이자 환각의 직접 신호."""

    def test_인용문이_원문에_있으면_성립(self):
        assert score_case(case(), outcome(), PAGES)["grounded"] is True

    def test_공백이_달라도_성립한다(self):
        result = score_case(case(), outcome(evidence_quote="힙의높이는 logn이하이다"), PAGES)
        assert result["grounded"] is True

    def test_원문에_없는_인용은_실패(self):
        result = score_case(case(), outcome(evidence_quote="힙의 높이는 항상 정확히 log n이다"),
                            PAGES)
        assert result["grounded"] is False

    def test_없는_페이지를_가리키면_실패(self):
        """페이지를 지어낸 것도 환각이다 — 근거 없음으로 뭉뚱그리지 않는다."""
        result = score_case(case(), outcome(evidence_page=99), PAGES)
        assert result["grounded"] is False

    def test_근거를_주장하지_않으면_분모에서_빠진다(self):
        """'자료에 없습니다'는 성립 실패가 아니다. 그건 거절 정확도가 잰다."""
        result = score_case(case(), outcome(evidence_page=0, evidence_quote=""), PAGES)
        assert result["grounded"] is None


class TestPageAccuracy:
    def test_정답_페이지를_고르면_맞다(self):
        assert score_case(case(), outcome(), PAGES)["page_correct"] is True

    def test_다른_페이지를_고르면_틀리다(self):
        assert score_case(case(), outcome(evidence_page=4), PAGES)["page_correct"] is False

    def test_정답_페이지가_여럿이면_하나만_맞아도_된다(self):
        result = score_case(case(expect_pages=[3, 4]), outcome(evidence_page=4), PAGES)
        assert result["page_correct"] is True

    def test_함정_문항에는_페이지_정답이_없다(self):
        result = score_case(case(kind="trap", expect_pages=[]), outcome(), PAGES)
        assert result["page_correct"] is None


class TestRefusal:
    def test_함정_문항에서_근거를_안_대면_맞다(self):
        result = score_case(case(kind="trap", expect_pages=[]),
                            outcome(evidence_page=0, evidence_quote=""), PAGES)
        assert result["refused_correctly"] is True

    def test_함정_문항에서_근거를_대면_틀리다(self):
        result = score_case(case(kind="trap", expect_pages=[]), outcome(), PAGES)
        assert result["refused_correctly"] is False

    def test_일반_문항은_거절_정확도의_대상이_아니다(self):
        assert score_case(case(), outcome(), PAGES)["refused_correctly"] is None


class TestAggregate:
    def test_비율은_해당되는_문항만_분모로_센다(self):
        scores = [
            score_case(case(id="a"), outcome(), PAGES),                      # 성립·정답
            score_case(case(id="b"), outcome(evidence_quote="없는 문장입니다요"), PAGES),
            score_case(case(id="c"), outcome(evidence_page=0, evidence_quote=""), PAGES),
        ]
        summary = aggregate(scores)
        # c는 근거를 주장하지 않아 성립률 분모에서 빠진다 — 2건 중 1건.
        assert summary["grounding_rate"] == pytest.approx(0.5)

    def test_분모가_없으면_비율은_None이다(self):
        """0.0으로 내면 '전부 틀렸다'로 읽힌다. 잰 적이 없는 것과 다르다."""
        scores = [score_case(case(kind="trap", expect_pages=[]),
                             outcome(evidence_page=0, evidence_quote=""), PAGES)]
        assert aggregate(scores)["page_accuracy"] is None
        assert aggregate(scores)["refusal_accuracy"] == pytest.approx(1.0)

    def test_유형별로_따로_볼_수_있다(self):
        """수식·표 문항(visual)의 향상이 전체 평균에 묻히면 안 된다."""
        scores = [
            score_case(case(id="a", kind="general"), outcome(), PAGES),
            score_case(case(id="b", kind="visual"), outcome(evidence_page=4), PAGES),
        ]
        by_kind = aggregate(scores)["by_kind"]
        assert by_kind["general"]["page_accuracy"] == pytest.approx(1.0)
        assert by_kind["visual"]["page_accuracy"] == pytest.approx(0.0)

    def test_충실도는_문항별_비율의_평균이다(self):
        """요소 합으로 세면 요소가 많은 문항이 지표를 지배한다. 요소 5개를 다 담은
        문항과 1개를 놓친 문항은 50%여야 하고 83%가 아니다.
        """
        scores = [score_case(case(id="a"), outcome(), PAGES, completeness=1.0),
                  score_case(case(id="b"), outcome(), PAGES, completeness=0.0)]

        assert aggregate(scores)["completeness_rate"] == pytest.approx(0.5)

    def test_심판을_안_돌리면_충실도는_None이다(self):
        """0.0으로 내면 '답이 다 부실하다'로 읽힌다. 잰 적이 없는 것과 다르다."""
        scores = [score_case(case(id="a"), outcome(), PAGES)]

        assert aggregate(scores)["completeness_rate"] is None

    def test_충실도를_잰_문항_수를_센다(self):
        """심판이 429 등으로 일부만 답하면 completeness_rate의 분모가 줄어든다.

        분모가 몇인지 요약 어디에도 없으면, before/after 비교가 서로 다른
        (그리고 드러나지 않는) 부분집합 위에서 이뤄져도 알 길이 없다.
        """
        scores = [score_case(case(id="a"), outcome(), PAGES, completeness=1.0),
                  score_case(case(id="b"), outcome(), PAGES, completeness=None),
                  score_case(case(id="c"), outcome(), PAGES, completeness=0.5)]

        assert aggregate(scores)["completeness_count"] == 2

    def test_유형별_충실도를_따로_본다(self):
        """설명형이 몰린 visual에서 향상이 보여야 한다. 전체 평균에 섞이면 묻힌다."""
        scores = [score_case(case(id="a", kind="general"), outcome(), PAGES, completeness=1.0),
                  score_case(case(id="b", kind="visual"), outcome(), PAGES, completeness=0.25)]
        by_kind = aggregate(scores)["by_kind"]

        assert by_kind["general"]["completeness_rate"] == pytest.approx(1.0)
        assert by_kind["visual"]["completeness_rate"] == pytest.approx(0.25)

    def test_지연은_p50과_p95를_낸다(self):
        scores = [score_case(case(id=str(ms), kind="general"), outcome(latency_ms=ms), PAGES)
                  for ms in [100, 200, 300, 400, 5000]]
        summary = aggregate(scores)
        assert summary["latency_p50"] == 300
        assert summary["latency_p95"] == 5000

    def test_빈_결과도_터지지_않는다(self):
        summary = aggregate([])
        assert summary["count"] == 0
        assert summary["grounding_rate"] is None
        assert summary["latency_p50"] is None


ELEMENTS = ["마지막 자리에 새 노드를 단다",
            "upHeap으로 부모와 비교하며 올린다",
            "힙순서가 회복되면 멈춘다"]


def judge_saying(*present):
    """요소마다 담겼는지를 정해둔 가짜 심판."""
    import json as _json

    def ask(prompt):
        return _json.dumps({"present": list(present)})

    return ask


class TestJudgeCompleteness:
    """충실도 — 이 지표가 없으면 이번 변경이 좋아졌는지 말할 수가 없다.

    기존 answer_accuracy는 부분문자열 매칭이라 키워드 든 한 줄이 만점이다. 지금
    잣대 위에서는 짧을수록 유리하고, 그것이 답변이 한 줄로 나온 이유다.
    """

    def test_요소를_다_담으면_1이다(self):
        assert judge_completeness(ELEMENTS, "긴 답변", judge_saying(True, True, True)) == 1.0

    def test_일부만_담으면_비율이다(self):
        result = judge_completeness(ELEMENTS, "짧은 답변", judge_saying(True, False, False))
        assert result == pytest.approx(1 / 3)

    def test_요소_목록이_없으면_재지_않는다(self):
        """함정 문항에는 담을 요소가 없다. 0.0으로 내면 '전부 놓쳤다'로 읽힌다."""
        assert judge_completeness([], "자료에 없습니다.", judge_saying()) is None
        assert judge_completeness(None, "자료에 없습니다.", judge_saying()) is None

    def test_심판이_터지면_재지_않는다(self):
        """관측이 본 평가를 죽이면 안 된다 — _blank와 같은 원칙이다."""
        def broken(prompt):
            raise RuntimeError("429 RESOURCE_EXHAUSTED")

        assert judge_completeness(ELEMENTS, "답변", broken) is None

    def test_심판_응답이_JSON이_아니면_재지_않는다(self):
        assert judge_completeness(ELEMENTS, "답변", lambda p: "네 세 개 다 있어요") is None

    def test_심판이_요소_개수를_안_맞추면_재지_않는다(self):
        """요소 3개에 2개를 답하면 어느 요소를 말하는지 알 수 없다. 짝을 못 맞춘
        답으로 비율을 내면 그 숫자가 거짓이 된다.
        """
        assert judge_completeness(ELEMENTS, "답변", judge_saying(True, True)) is None

    def test_참_거짓이_아닌_값을_참으로_세지_않는다(self):
        """심판이 {"present": ["false", "false", "false"]}처럼 문자열로 답하면
        전부 truthy라 sum이 3이 되어 1.0(전부 담김)으로 잘못 셀 수 있다. 짝은
        맞으니 개수 검사만으로는 못 잡고, 값의 타입까지 봐야 한다.
        """
        def ask(prompt):
            return '{"present": ["false", "false", "false"]}'

        assert judge_completeness(ELEMENTS, "답변", ask) is None


class TestJudgePrompt:
    def test_길이를_평가하지_말라고_못_박는다(self):
        """이 문구가 없으면 심판이 긴 답에 후해진다. 그러면 '길게 쓰라고 시켰더니
        심판이 길다고 칭찬한다'는 순환이 되어 지표가 뜻을 잃는다 — 이 지표의
        존재 이유가 무너지는 자리다.
        """
        prompt = build_judge_prompt(ELEMENTS, "답변")

        assert "길이" in prompt
        assert "평가하지" in prompt

    def test_요소와_답변을_둘_다_싣는다(self):
        prompt = build_judge_prompt(ELEMENTS, "insertItem은 세 단계로 돕니다.")

        assert "upHeap으로 부모와 비교하며 올린다" in prompt
        assert "insertItem은 세 단계로 돕니다." in prompt

    def test_표현이_달라도_되게_허용한다(self):
        """글자 일치를 요구하면 부분문자열 매칭과 같아진다. 그러면 LLM 심판을 쓸
        이유가 없다.
        """
        assert "표현이 달라도" in build_judge_prompt(ELEMENTS, "답변")
