"""답변 내용 채점과 재시도.

**왜 이걸 뒤늦게 넣는가.** 기준선을 처음 재보니 페이지도 맞고 인용도 성립하는데
답이 틀린 경우가 나왔다 — 원문 ⌊i/2⌋를 pypdf가 'i/2'로 뭉개서, 모델이 성실하게
'i/2'라고 답했다. 근거 지표 셋으로는 이게 안 잡힌다. 멀티모달(계획 C)이 고치려는
게 정확히 이 오류라, 잣대가 이걸 못 재면 before/after가 보이지 않는다.
"""
import pytest

from qna.services.evaluation import aggregate, score_case, with_retry

PAGES = {15: "첨자 i에 존재하는 노드에 대해 부모는 첨자 i에 존재한다.",
         16: "연결 O(1) O(log n) O(1) O(log n) O(n) 순차 O(1) O(log n) O(1) O(1) O(n)"}


def case(**overrides):
    base = {"id": "v1", "week": 6, "kind": "visual", "expect_pages": [15],
            "question": "부모는 몇 번 첨자인가요?"}
    return {**base, **overrides}


def outcome(**overrides):
    base = {"answer": "부모는 첨자 ⌊i/2⌋에 위치합니다.", "evidence_page": 15,
            "evidence_quote": "부모는 첨자 i에 존재", "latency_ms": 10}
    return {**base, **overrides}


class TestAnswerAccuracy:
    def test_요구한_표현이_다_있으면_맞다(self):
        spec = {"all": ["O(log n)", "O(1)"]}
        result = score_case(case(expect_answer=spec),
                            outcome(answer="연결은 O(log n), 순차는 O(1)입니다."), PAGES)
        assert result["answer_correct"] is True

    def test_하나라도_빠지면_틀리다(self):
        spec = {"all": ["O(log n)", "O(1)"]}
        result = score_case(case(expect_answer=spec),
                            outcome(answer="둘 다 O(n)입니다."), PAGES)
        assert result["answer_correct"] is False

    def test_여러_표현_중_하나만_맞아도_된다(self):
        """같은 뜻을 여러 방식으로 쓴다 — ⌊i/2⌋, i/2의 바닥, i를 2로 나눈 몫."""
        spec = {"any": ["⌊i/2⌋", "바닥", "내림", "몫"]}
        result = score_case(case(expect_answer=spec),
                            outcome(answer="부모는 i를 2로 나눈 몫입니다."), PAGES)
        assert result["answer_correct"] is True

    def test_틀린_표현이_섞이면_틀리다(self):
        """'i/2'라고만 답하는 게 정확히 우리가 잡으려는 오류다."""
        spec = {"any": ["⌊i/2⌋", "바닥"], "none": ["첨자 i/2에", "i/2에 위치"]}
        result = score_case(case(expect_answer=spec),
                            outcome(answer="부모는 첨자 i/2에 위치합니다."), PAGES)
        assert result["answer_correct"] is False

    def test_공백이_달라도_알아본다(self):
        spec = {"all": ["O(log n)"]}
        result = score_case(case(expect_answer=spec),
                            outcome(answer="수행시간은 O(logn)입니다."), PAGES)
        assert result["answer_correct"] is True

    def test_정답_규칙이_없는_문항은_대상이_아니다(self):
        """30문항 전부에 정답 문자열을 붙이는 건 과하다. 필요한 곳만 붙인다."""
        assert score_case(case(), outcome(), PAGES)["answer_correct"] is None

    def test_전체_지표에_답변_정확도가_들어간다(self):
        scores = [
            score_case(case(id="a", expect_answer={"all": ["O(1)"]}),
                       outcome(answer="O(1)입니다."), PAGES),
            score_case(case(id="b", expect_answer={"all": ["O(1)"]}),
                       outcome(answer="O(n)입니다."), PAGES),
            score_case(case(id="c"), outcome(), PAGES),  # 규칙 없음 — 분모에서 빠진다
        ]
        assert aggregate(scores)["answer_accuracy"] == pytest.approx(0.5)


class TestWithRetry:
    """무료 티어가 분당 15회라 30문항을 연달아 돌리면 반드시 429가 난다."""

    def test_성공하면_그대로_돌려준다(self):
        wrapped = with_retry(lambda w, q, h: {"answer": q}, retries=2, sleep=lambda s: None)
        assert wrapped(6, "질문", [])["answer"] == "질문"

    def test_할당량_초과는_기다렸다_다시_시도한다(self):
        calls = []

        def flaky(week, question, history):
            calls.append(question)
            if len(calls) < 3:
                raise RuntimeError("429 RESOURCE_EXHAUSTED ... 'retryDelay': '6s'")
            return {"answer": "됐다"}

        slept = []
        wrapped = with_retry(flaky, retries=3, sleep=slept.append)
        assert wrapped(6, "질문", [])["answer"] == "됐다"
        # 서버가 알려준 대기 시간을 존중한다 — 임의로 정한 값보다 정확하다.
        assert slept == [6, 6]

    def test_할당량_말고_다른_오류는_바로_올린다(self):
        """프롬프트 버그를 재시도로 덮으면 진짜 원인이 안 보인다."""
        def broken(week, question, history):
            raise ValueError("프롬프트 구성 오류")

        wrapped = with_retry(broken, retries=3, sleep=lambda s: None)
        with pytest.raises(ValueError):
            wrapped(6, "질문", [])

    def test_계속_실패하면_결국_올린다(self):
        def always(week, question, history):
            raise RuntimeError("429 RESOURCE_EXHAUSTED")

        wrapped = with_retry(always, retries=2, sleep=lambda s: None)
        with pytest.raises(RuntimeError):
            wrapped(6, "질문", [])

    def test_인자가_하나뿐인_심판도_감쌀_수_있다(self):
        """ask는 (week, question, history) 셋인데 judge(prompt)는 하나다.

        심판이 ask보다 호출 빈도가 낮지 않은데(문항당 하나씩 더 붐) 감싸지
        못하면, 할당량 429를 유일하게 기다리지 않는 호출자가 되어 지표가
        조용히 일부 문항으로만 계산된다.
        """
        calls = []

        def flaky_judge(prompt):
            calls.append(prompt)
            if len(calls) < 2:
                raise RuntimeError("429 RESOURCE_EXHAUSTED ... 'retryDelay': '3s'")
            return '{"present": [true]}'

        slept = []
        wrapped = with_retry(flaky_judge, retries=2, sleep=slept.append)

        assert wrapped("요소가 담겼는가") == '{"present": [true]}'
        assert slept == [3]
