"""평가 지표 채점 — 이 잣대가 캐싱·멀티모달·모델 교체의 판정 기준이 된다.

잣대 자체가 틀리면 그 위의 모든 비교가 무의미하므로, 경계를 촘촘히 박아둔다.
"""
import pytest

from qna.services.evaluation import aggregate, score_case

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
