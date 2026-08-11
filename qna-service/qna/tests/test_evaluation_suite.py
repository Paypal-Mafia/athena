"""문항 세트 적재와 실행 루프.

세트가 조용히 망가지면 지표는 계속 나오는데 뜻이 없다. 적재 단계에서 크게
터뜨린다 — 틀린 잣대는 없는 잣대보다 나쁘다.
"""
import json

import pytest

from qna.services.evaluation import load_suite, run_suite

PAGES = {
    3: "힙순서 속성은 key(v)가 key(parent(v))보다 크거나 같아야 성립한다.",
    4: "n개의 키를 저장한 힙의 높이는 O(log n)이다.",
}
MATERIALS = {6: PAGES}


def write(tmp_path, cases, **extra):
    path = tmp_path / "suite.json"
    path.write_text(json.dumps({"name": "t", "cases": cases, **extra}, ensure_ascii=False),
                    encoding="utf-8")
    return path


def general(**overrides):
    base = {"id": "g1", "week": 6, "kind": "general",
            "question": "힙의 높이가 왜 log n인가요?", "expect_pages": [4]}
    return {**base, **overrides}


class TestLoadSuite:
    def test_문항을_읽는다(self, tmp_path):
        suite = load_suite(write(tmp_path, [general()]))
        assert suite["name"] == "t"
        assert suite["cases"][0]["id"] == "g1"

    def test_id가_겹치면_거부한다(self, tmp_path):
        path = write(tmp_path, [general(), general(question="다른 질문인가요?")])
        with pytest.raises(ValueError, match="id"):
            load_suite(path)

    def test_모르는_유형은_거부한다(self, tmp_path):
        with pytest.raises(ValueError, match="kind"):
            load_suite(write(tmp_path, [general(kind="어려운질문")]))

    def test_함정이_아닌데_정답_페이지가_없으면_거부한다(self, tmp_path):
        """정답지 없는 문항은 채점이 안 되는데 개수만 채운다."""
        with pytest.raises(ValueError, match="expect_pages"):
            load_suite(write(tmp_path, [general(expect_pages=[])]))

    def test_함정에_정답_페이지가_있으면_거부한다(self, tmp_path):
        with pytest.raises(ValueError, match="expect_pages"):
            load_suite(write(tmp_path, [general(kind="trap", expect_pages=[4])]))

    def test_후속_질문에_맥락이_없으면_거부한다(self, tmp_path):
        """맥락 없는 후속 질문은 그냥 일반 질문이다. 유형이 거짓말이 된다."""
        with pytest.raises(ValueError, match="context"):
            load_suite(write(tmp_path, [general(kind="followup")]))

    def test_함정에_요소가_있으면_거부한다(self, tmp_path):
        """거절이 정답인 문항에 담을 요소가 있다는 건 세트가 스스로 모순인 것이다.
        그런 문항은 충실도를 재려 들고, 잘 거절한 답이 0점을 받는다.
        """
        with pytest.raises(ValueError, match="expect_elements"):
            load_suite(write(tmp_path, [general(kind="trap", expect_pages=[],
                                                expect_elements=["가"])]))

    def test_요소를_문자열_하나로_적으면_거부한다(self, tmp_path):
        """대괄호를 빠뜨리면 문자열이 그대로 온다 — 흔한 실수다.

        검사가 없으면 build_judge_prompt가 그 문자열을 글자 하나씩 번호 매겨
        심판에게 묻고, 심판이 우연히 글자 수만큼 불리언을 돌려주면 길이 검사를
        통과해 무의미한 비율이 completeness_rate에 섞여 들어간다.
        """
        with pytest.raises(ValueError, match="expect_elements"):
            load_suite(write(tmp_path, [general(
                expect_elements="마지막 자리에 새 노드를 단다")]))

    def test_요소_목록에_문자열이_아닌_항목이_있으면_거부한다(self, tmp_path):
        with pytest.raises(ValueError, match="expect_elements"):
            load_suite(write(tmp_path, [general(expect_elements=["가", 1])]))

    def test_요소가_없어도_적재된다(self, tmp_path):
        """요소 작성은 자료 접근을 요구하는 별도 작업이다. 없는 동안에도 기존
        지표는 그대로 돌아야 한다 — 필수로 만들면 세트가 못 열린다.
        """
        suite = load_suite(write(tmp_path, [general()]))

        assert suite["cases"][0].get("expect_elements") is None


class TestRunSuite:
    def test_문항마다_채점_결과가_나온다(self):
        def ask(week, question, history):
            return {"answer": "그렇습니다.", "evidence_page": 4,
                    "evidence_quote": "높이는 O(log n)이다", "latency_ms": 100}

        scores = run_suite([general()], MATERIALS, ask)
        assert len(scores) == 1
        assert scores[0]["grounded"] is True

    def test_후속_질문은_맥락_질문을_먼저_묻는다(self):
        seen = []

        def ask(week, question, history):
            seen.append((question, [q for q, _ in history]))
            return {"answer": f"{question}에 대한 답", "evidence_page": 4,
                    "evidence_quote": "높이는 O(log n)이다", "latency_ms": 10}

        case = general(id="f1", kind="followup", question="그럼 왜 그런가요?",
                       context=["힙이 뭔가요?"])
        run_suite([case], MATERIALS, ask)

        assert seen[0][0] == "힙이 뭔가요?"
        assert seen[0][1] == []
        # 본 질문을 물을 땐 앞 문답이 이력으로 들어가 있어야 한다.
        assert seen[1] == ("그럼 왜 그런가요?", ["힙이 뭔가요?"])

    def test_맥락_질문은_채점되지_않는다(self):
        """맥락은 무대 장치다. 그걸 채점하면 문항 수가 부풀려진다."""
        def ask(week, question, history):
            return {"answer": "답", "evidence_page": 0, "evidence_quote": "",
                    "latency_ms": 10}

        case = general(id="f1", kind="followup", question="그럼요?",
                       context=["첫 질문?", "둘째 질문?"])
        assert len(run_suite([case], MATERIALS, ask)) == 1

    def test_한_문항이_터져도_나머지를_계속_잰다(self):
        """30문항 중 하나가 타임아웃 났다고 전체를 버리면 재실행 비용이 크다."""
        def ask(week, question, history):
            if question.startswith("두번째"):
                raise RuntimeError("타임아웃")
            return {"answer": "답", "evidence_page": 4,
                    "evidence_quote": "높이는 O(log n)이다", "latency_ms": 10}

        scores = run_suite(
            [general(id="a"), general(id="b", question="두번째 질문인가요?"), general(id="c")],
            MATERIALS, ask)
        assert [s["id"] for s in scores] == ["a", "b", "c"]
        assert scores[1]["error"] == "타임아웃"
        # 터진 문항은 어느 지표의 분모에도 들어가지 않는다.
        assert scores[1]["grounded"] is None
        assert scores[1]["page_correct"] is None

    def test_심판을_주면_문항마다_충실도를_잰다(self):
        def ask(week, question, history):
            return {"answer": "세 단계로 돕니다.", "evidence_page": 4,
                    "evidence_quote": "높이는 O(log n)이다", "latency_ms": 10}

        def judge(prompt):
            return json.dumps({"present": [True, False]})

        scores = run_suite([general(expect_elements=["가", "나"])], MATERIALS, ask,
                           judge=judge)

        assert scores[0]["completeness"] == pytest.approx(0.5)

    def test_심판을_안_주면_부르지_않는다(self):
        """기본이 꺼짐이어야 한다 - 심판은 문항당 호출을 하나 더해 무료 티어
        할당량에 두 배로 빨리 걸린다.
        """
        def ask(week, question, history):
            return {"answer": "답", "evidence_page": 4,
                    "evidence_quote": "높이는 O(log n)이다", "latency_ms": 10}

        scores = run_suite([general(expect_elements=["가", "나"])], MATERIALS, ask)

        assert scores[0]["completeness"] is None

    def test_터진_문항에는_충실도가_없다(self):
        def ask(week, question, history):
            raise RuntimeError("타임아웃")

        scores = run_suite([general(expect_elements=["가"])], MATERIALS, ask,
                           judge=lambda p: json.dumps({"present": [True]}))

        assert scores[0]["completeness"] is None
