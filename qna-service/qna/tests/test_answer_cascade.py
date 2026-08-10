"""빠른 모델을 먼저 쓰고, 근거가 성립하지 않을 때만 정확한 모델로 되묻는다.

**왜 이게 되는가.** 우리는 인용문이 원문에서 되찾아지는지 **런타임에 공짜로**
검증할 수 있다 — LLM 심판이 아니라 문자열 매칭이라 결정적이고 비용이 0이다.
화면에 근거를 칠하려고 만든 locate_evidence가 그대로 심판이 된다.

**측정치가 이 설계를 가리켰다.** 각 3회 평균:

                    Mercury 2   Gemini flash-lite
    근거 페이지 정확도    100%        100%
    답변 정확도          92.6%       94.4%
    인용문 성립률        82.7%       98.7%   ← 여기서만 진다
    지연 p50           1,047ms     2,184ms

Mercury가 못하는 건 "글자 그대로 옮기기" 하나뿐이고, 그게 우리가 검증할 수
있는 유일한 것이다. 그래서 빠른 쪽을 먼저 쓰고 검증에 걸릴 때만 되돌린다.

**근거를 주장하지 않은 답은 되묻지 않는다.** "자료에 없습니다"는 실패가 아니라
옳은 거절이고, 함정 질문에서 두 모델 모두 100%다. 되물으면 비용만 든다.
"""
import pytest

from qna.services.answer import cascade

PAGES = {4: "n개의 키를 저장한 힙의 높이는 O(log n)이다."}


def draft(page=4, quote="힙의 높이는 O(log n)이다", content="그렇습니다."):
    return {"content": content, "evidence_page": page, "evidence_quote": quote}


class TestCascade:
    def test_첫_모델이_통과하면_거기서_멈춘다(self):
        tried = []

        def attempt(model):
            tried.append(model)
            return draft()

        result, used = cascade(["fast", "careful"], attempt, PAGES)

        assert tried == ["fast"]          # 두 번째는 부르지도 않는다
        assert used == ["fast"]
        assert result["evidence_quote"] == "힙의 높이는 O(log n)이다"

    def test_인용이_원문에_없으면_다음_모델로_되묻는다(self):
        tried = []

        def attempt(model):
            tried.append(model)
            if model == "fast":
                return draft(quote="힙의 높이는 항상 정확히 log n이다")   # 지어낸 인용
            return draft()

        result, used = cascade(["fast", "careful"], attempt, PAGES)

        assert used == ["fast", "careful"]
        assert result["evidence_quote"] == "힙의 높이는 O(log n)이다"

    def test_없는_페이지를_가리켜도_되묻는다(self):
        def attempt(model):
            return draft(page=99) if model == "fast" else draft()

        _, used = cascade(["fast", "careful"], attempt, PAGES)
        assert used == ["fast", "careful"]

    def test_근거를_주장하지_않은_답은_되묻지_않는다(self):
        """'자료에 없습니다'는 실패가 아니라 옳은 거절이다. 되물으면 비용만 든다."""
        tried = []

        def attempt(model):
            tried.append(model)
            return draft(page=None, quote="", content="자료에 없습니다.")

        result, used = cascade(["fast", "careful"], attempt, PAGES)

        assert tried == ["fast"]
        assert result["content"] == "자료에 없습니다."

    def test_다_실패하면_마지막_답이라도_쓴다(self):
        """되묻기가 다 실패했다고 답을 버리면, 근거 없는 답보다 못한 무답이 된다."""
        def attempt(model):
            return draft(quote=f"{model}이 지어낸 인용문입니다")

        result, used = cascade(["fast", "careful"], attempt, PAGES)

        assert used == ["fast", "careful"]
        assert result["evidence_quote"] == "careful이 지어낸 인용문입니다"

    def test_모델이_답을_못_내면_다음으로_넘어간다(self):
        def attempt(model):
            return None if model == "fast" else draft()

        result, used = cascade(["fast", "careful"], attempt, PAGES)

        assert used == ["fast", "careful"]
        assert result is not None

    def test_전부_답을_못_내면_None이다(self):
        result, used = cascade(["fast", "careful"], lambda model: None, PAGES)

        assert result is None
        assert used == ["fast", "careful"]

    def test_자료가_없으면_되묻지_않는다(self):
        """검증할 원문이 없으면 심판이 없다. 되물어도 판단 근거가 안 생긴다."""
        tried = []

        def attempt(model):
            tried.append(model)
            return draft(page=4, quote="아무 인용문입니다")

        cascade(["fast", "careful"], attempt, None)
        assert tried == ["fast"]

    def test_모델이_하나면_그냥_한_번_부른다(self):
        tried = []

        def attempt(model):
            tried.append(model)
            return draft(quote="지어낸 인용문입니다")

        result, used = cascade(["only"], attempt, PAGES)

        assert tried == ["only"] and used == ["only"]
        assert result is not None


@pytest.mark.django_db
class TestGenerateAnswerUsesCascade:
    """제품 경로가 실제로 되묻는가. cascade()만 맞고 배선이 틀리면 소용없다."""

    MATERIAL = {4: "n개의 키를 저장한 힙의 높이는 O(log n)이다."}

    def _reply(self, quote):
        import json
        return json.dumps({"answer": "그렇습니다.", "evidence_page": 4,
                           "evidence_quote": quote}, ensure_ascii=False)

    def test_빠른_모델의_인용이_안_맞으면_기본_모델로_되묻는다(self, offering, monkeypatch):
        from qna.services import answer as answer_service

        monkeypatch.setenv("GEMINI_API_KEY", "test-key")
        monkeypatch.setenv("INCEPTION_API_KEY", "test-key")
        monkeypatch.setenv("QNA_MODEL", "gemini-3.1-flash-lite")
        monkeypatch.setenv("QNA_FAST_MODEL", "mercury-2")
        tried = []

        def fake(prompt, model=None):
            tried.append(model)
            return self._reply("지어낸 인용문입니다"
                               if model == "mercury-2" else "힙의 높이는 O(log n)이다")

        monkeypatch.setattr(answer_service, "_call_model", fake)
        draft = answer_service.generate_answer(offering, "질문", 5, pages=self.MATERIAL)

        assert tried == ["mercury-2", "gemini-3.1-flash-lite"]
        assert draft["evidence_quote"] == "힙의 높이는 O(log n)이다"

    def test_빠른_모델이_맞히면_한_번만_부른다(self, offering, monkeypatch):
        from qna.services import answer as answer_service

        monkeypatch.setenv("GEMINI_API_KEY", "test-key")
        monkeypatch.setenv("INCEPTION_API_KEY", "test-key")
        monkeypatch.setenv("QNA_MODEL", "gemini-3.1-flash-lite")
        monkeypatch.setenv("QNA_FAST_MODEL", "mercury-2")
        tried = []

        def fake(prompt, model=None):
            tried.append(model)
            return self._reply("힙의 높이는 O(log n)이다")

        monkeypatch.setattr(answer_service, "_call_model", fake)
        answer_service.generate_answer(offering, "질문", 5, pages=self.MATERIAL)

        assert tried == ["mercury-2"]

    def test_빠른_모델을_안_두면_지금까지처럼_한_번만_부른다(self, offering, monkeypatch):
        """이 설정이 기본이다. 켜지 않으면 동작이 조금도 바뀌지 않아야 한다."""
        from qna.services import answer as answer_service

        monkeypatch.setenv("GEMINI_API_KEY", "test-key")
        monkeypatch.delenv("QNA_FAST_MODEL", raising=False)
        tried = []

        def fake(prompt, model=None):
            tried.append(model)
            return self._reply("지어낸 인용문입니다")   # 성립 안 해도 되묻지 않는다

        monkeypatch.setattr(answer_service, "_call_model", fake)
        answer_service.generate_answer(offering, "질문", 5, pages=self.MATERIAL)

        assert len(tried) == 1


class TestCascadeModels:
    """어느 모델을 어느 순서로 쓸지는 환경변수가 정한다 — 코드를 고치지 않고 실험한다."""

    def test_빠른_모델이_지정되면_앞에_온다(self, monkeypatch):
        from qna.services.answer import cascade_models

        monkeypatch.setenv("QNA_FAST_MODEL", "mercury-2")
        monkeypatch.setenv("QNA_MODEL", "gemini-3.1-flash-lite")

        assert cascade_models() == ["mercury-2", "gemini-3.1-flash-lite"]

    def test_지정되지_않으면_기본_모델_하나뿐이다(self, monkeypatch):
        from qna.services.answer import cascade_models

        monkeypatch.delenv("QNA_FAST_MODEL", raising=False)
        monkeypatch.setenv("QNA_MODEL", "gemini-3.1-flash-lite")

        assert cascade_models() == ["gemini-3.1-flash-lite"]

    def test_같은_모델을_두_번_넣지_않는다(self, monkeypatch):
        from qna.services.answer import cascade_models

        monkeypatch.setenv("QNA_FAST_MODEL", "gemini-3.1-flash-lite")
        monkeypatch.setenv("QNA_MODEL", "gemini-3.1-flash-lite")

        assert cascade_models() == ["gemini-3.1-flash-lite"]
