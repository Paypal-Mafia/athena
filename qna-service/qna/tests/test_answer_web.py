"""강의자료에 없는 질문은 인터넷 검색으로 답한다 — 자료 근거 경로는 건드리지 않는다.

**왜 한 호출에 섞지 않는가.** 우리의 유일한 자동 잣대가 "인용문이 원문에서
되찾아지는가"다. 같은 호출에 검색 결과를 함께 주면 모델이 웹 문장을
evidence_quote에 옮겨 적고, 그러면 근거 성립률이 무너진다. 게다가 그때 우리는
성립률이 떨어진 이유가 웹 때문인지 추출 때문인지 구분할 수 없게 된다 —
계측기를 망가뜨리는 변경이다.

그래서 **2단계**로 둔다. 1단계는 지금까지와 글자 하나 다르지 않게 자료로
답한다. 그 답이 근거를 못 찾았을 때만 2단계로 검색을 켜서 다시 묻는다.

**왜 2단계에는 자료 전문을 싣지 않는가.** 정의상 자료에 없는 질문이다. 5,000
토큰을 다시 실어봐야 답이 나아지지 않고, 실으면 모델이 그 안에서 인용문을
고르려 든다 — 없는 근거를 만들어내는 바로 그 경로다.

**평가는 이 기능을 끈 채로 돌린다.** 함정 문항(전체의 20%)이 재는 것이
"자료에 없으면 거절하는가"인데, 켜면 거절하지 않고 검색으로 답하는 게 정답이
된다. 잣대와 제품이 서로 다른 것을 옳다고 하면 잣대를 못 믿는다.
"""
import json
from types import SimpleNamespace

import pytest

from qna.services import answer as answer_service


def _reply(page=0, quote="", content="자료에 없습니다."):
    return json.dumps({"answer": content, "evidence_page": page,
                       "evidence_quote": quote}, ensure_ascii=False)


PAGES = {4: "n개의 키를 저장한 힙의 높이는 O(log n)이다."}


def _grounding(*pairs):
    """google-genai가 검색 근거를 담아 보내는 모양을 흉내낸 응답."""
    chunks = [SimpleNamespace(web=SimpleNamespace(title=title, uri=uri))
              for title, uri in pairs]
    return SimpleNamespace(candidates=[
        SimpleNamespace(grounding_metadata=SimpleNamespace(grounding_chunks=chunks))
    ])


class TestWebPrompt:
    def test_자료_전문을_싣지_않는다(self, offering):
        """정의상 자료에 없는 질문이다. 실으면 없는 근거를 그 안에서 고르려 든다."""
        prompt = answer_service.build_web_prompt(
            offering, "레드블랙 트리가 뭐야?", 5, pages=PAGES)

        assert "=== 강의자료 ===" not in prompt
        assert "힙의 높이는" not in prompt

    def test_수업과_주차와_질문을_싣는다(self, offering):
        prompt = answer_service.build_web_prompt(offering, "레드블랙 트리가 뭐야?", 5)

        assert offering.name in prompt
        assert "5주차" in prompt
        assert "레드블랙 트리가 뭐야?" in prompt

    def test_이전_대화를_싣는다(self, offering):
        """후속 질문("그럼 그건 왜 그래?")은 앞 문답 없이는 뜻이 통하지 않는다."""
        prompt = answer_service.build_web_prompt(
            offering, "그럼 그건 왜 그래?", 5, history=[("힙이 뭐야?", "완전이진트리입니다.")])

        assert "완전이진트리입니다." in prompt

    def test_인용_규칙을_싣지_않는다(self, offering):
        """자료에서 그대로 복사하라는 규칙은 자료가 없는 이 단계에서 해로울 뿐이다."""
        prompt = answer_service.build_web_prompt(offering, "질문", 5)

        assert "evidence_quote" not in prompt


class TestExtractSources:
    def test_검색_근거에서_제목과_주소를_뽑는다(self):
        from qna.services.websearch import extract_sources

        sources = extract_sources(_grounding(
            ("wikipedia.org", "https://example.test/a"),
            ("geeksforgeeks.org", "https://example.test/b"),
        ))

        assert sources == [
            {"title": "wikipedia.org", "uri": "https://example.test/a"},
            {"title": "geeksforgeeks.org", "uri": "https://example.test/b"},
        ]

    def test_같은_주소는_한_번만_남긴다(self):
        from qna.services.websearch import extract_sources

        sources = extract_sources(_grounding(
            ("wikipedia.org", "https://example.test/a"),
            ("wikipedia.org", "https://example.test/a"),
        ))

        assert len(sources) == 1

    def test_주소가_없는_근거는_버린다(self):
        from qna.services.websearch import extract_sources

        response = SimpleNamespace(candidates=[SimpleNamespace(
            grounding_metadata=SimpleNamespace(grounding_chunks=[
                SimpleNamespace(web=SimpleNamespace(title="제목만", uri="")),
                SimpleNamespace(web=None),
            ]))])

        assert extract_sources(response) == []

    def test_너무_많으면_앞에서_자른다(self):
        """출처를 30개 늘어놓으면 답변보다 목록이 길어진다."""
        from qna.services.websearch import MAX_SOURCES, extract_sources

        sources = extract_sources(_grounding(
            *((f"s{i}.test", f"https://example.test/{i}") for i in range(20))))

        assert len(sources) == MAX_SOURCES

    def test_검색을_안_쓴_응답이면_빈_목록이다(self):
        from qna.services.websearch import extract_sources

        assert extract_sources(SimpleNamespace(candidates=None)) == []
        assert extract_sources(SimpleNamespace()) == []


class TestWebModel:
    """검색은 Gemini만 한다. Mercury(diffusion)에는 검색 도구가 없다."""

    def test_지정하면_그것을_쓴다(self, monkeypatch):
        monkeypatch.setenv("QNA_WEB_MODEL", "gemini-3.1-pro")

        assert answer_service.web_model() == "gemini-3.1-pro"

    def test_안_지정하면_기본_모델을_쓴다(self, monkeypatch):
        monkeypatch.delenv("QNA_WEB_MODEL", raising=False)
        monkeypatch.setenv("QNA_MODEL", "gemini-3.1-flash")

        assert answer_service.web_model() == "gemini-3.1-flash"

    def test_기본_모델이_Mercury면_Gemini로_되돌린다(self, monkeypatch):
        """Mercury에 검색을 시키면 그냥 지어낸다. 검색 없는 검색이 가장 나쁘다."""
        monkeypatch.delenv("QNA_WEB_MODEL", raising=False)
        monkeypatch.setenv("QNA_MODEL", "mercury-2")

        assert answer_service.web_model() == answer_service.DEFAULT_MODEL


@pytest.mark.django_db
class TestWebFallback:
    """제품 경로가 실제로 갈아끼우는가."""

    def _wire(self, monkeypatch, reply, web=("인터넷에서 찾은 답입니다.", None)):
        monkeypatch.setenv("GEMINI_API_KEY", "test-key")
        monkeypatch.setenv("QNA_WEB_SEARCH", "1")
        monkeypatch.setattr(answer_service, "_call_model",
                            lambda prompt, model=None: reply)
        called = []
        text, sources = web
        sources = sources if sources is not None else [
            {"title": "wikipedia.org", "uri": "https://example.test/a"}]

        def fake_web(prompt, model):
            called.append(model)
            return text, sources

        monkeypatch.setattr(answer_service, "_call_web", fake_web)
        return called

    def test_자료에_근거가_없으면_인터넷으로_답한다(self, offering, monkeypatch):
        called = self._wire(monkeypatch, _reply())

        draft = answer_service.generate_answer(offering, "레드블랙 트리가 뭐야?", 5,
                                               pages=PAGES)

        assert called == [answer_service.DEFAULT_MODEL]
        assert draft["content"] == "인터넷에서 찾은 답입니다."
        assert draft["source"] == answer_service.SOURCE_WEB
        assert draft["web_sources"] == [
            {"title": "wikipedia.org", "uri": "https://example.test/a"}]

    def test_인터넷_답에는_자료_근거를_붙이지_않는다(self, offering, monkeypatch):
        """자료에서 온 게 아닌데 자료 페이지를 가리키면 화면이 거짓말을 한다.

        모델이 자료에 없는 페이지(p.99)를 가리킨 경우다 — 1단계가 그 근거를
        버리므로 자료에 근거가 없는 것과 같아지고, 검색으로 넘어간다.
        """
        self._wire(monkeypatch, _reply(page=99, quote="없는 페이지의 인용문입니다"))

        draft = answer_service.generate_answer(offering, "질문", 5, pages=PAGES)

        assert draft["source"] == answer_service.SOURCE_WEB
        assert draft["evidence_page"] is None
        assert draft["evidence_quote"] == ""

    def test_인용문만_어긋난_답은_검색으로_갈아끼우지_않는다(self, offering, monkeypatch):
        """이 경계가 이 기능에서 가장 중요하다.

        모델이 있는 페이지를 가리켰는데 인용문이 원문에서 안 찾아진 경우다.
        실측(각 3회)에서 Mercury는 인용문 성립률 82.7%인데 답변 정확도는
        92.6%였다 — 글자를 그대로 못 옮긴 17%는 대부분 **답 자체는 자료에 근거해
        맞은** 경우다. 그걸 검색으로 갈아끼우면 맞은 답을 버리고 돈과 시간을 쓴다.

        이 상황은 이미 캐스케이드가 맡는다(정확한 모델로 되묻는다). 검색이 맡을
        조건은 모델이 스스로 "자료에 근거가 없다"고 말한 때다.
        """
        called = self._wire(monkeypatch, _reply(page=4, quote="없는 인용문입니다",
                                                content="힙의 높이는 O(log n)입니다."))

        draft = answer_service.generate_answer(offering, "질문", 5, pages=PAGES)

        assert called == []
        assert draft["source"] == answer_service.SOURCE_MATERIAL
        assert draft["content"] == "힙의 높이는 O(log n)입니다."

    def test_자료에_근거가_있으면_인터넷을_부르지_않는다(self, offering, monkeypatch):
        called = self._wire(
            monkeypatch, _reply(page=4, quote="힙의 높이는 O(log n)이다", content="그렇습니다."))

        draft = answer_service.generate_answer(offering, "힙의 높이는?", 5, pages=PAGES)

        assert called == []
        assert draft["content"] == "그렇습니다."
        assert draft["source"] == answer_service.SOURCE_MATERIAL
        assert draft["web_sources"] == []

    def test_끄면_부르지_않는다(self, offering, monkeypatch):
        called = self._wire(monkeypatch, _reply())
        monkeypatch.setenv("QNA_WEB_SEARCH", "0")

        draft = answer_service.generate_answer(offering, "질문", 5, pages=PAGES)

        assert called == []
        assert draft["content"] == "자료에 없습니다."
        assert draft["source"] == answer_service.SOURCE_MATERIAL

    def test_평가_경로는_끈다(self, offering, monkeypatch):
        """함정 문항이 재는 것은 '거절하는가'다. 검색으로 답하면 잣대가 무의미해진다."""
        called = self._wire(monkeypatch, _reply())

        draft = answer_service.generate_answer(offering, "질문", 5, pages=PAGES,
                                               allow_web=False)

        assert called == []
        assert draft["source"] == answer_service.SOURCE_MATERIAL

    def test_검색이_실패하면_1단계_답을_그대로_쓴다(self, offering, monkeypatch):
        """폴백의 폴백. 검색이 죽었다고 답을 버리면 무답이 된다."""
        monkeypatch.setenv("GEMINI_API_KEY", "test-key")
        monkeypatch.setenv("QNA_WEB_SEARCH", "1")
        monkeypatch.setattr(answer_service, "_call_model",
                            lambda prompt, model=None: _reply())

        def boom(prompt, model):
            raise RuntimeError("검색 실패")

        monkeypatch.setattr(answer_service, "_call_web", boom)
        draft = answer_service.generate_answer(offering, "질문", 5, pages=PAGES)

        assert draft["content"] == "자료에 없습니다."
        assert draft["source"] == answer_service.SOURCE_MATERIAL

    def test_검색이_빈_답을_주면_1단계_답을_그대로_쓴다(self, offering, monkeypatch):
        self._wire(monkeypatch, _reply(), web=("   ", []))

        draft = answer_service.generate_answer(offering, "질문", 5, pages=PAGES)

        assert draft["content"] == "자료에 없습니다."
        assert draft["source"] == answer_service.SOURCE_MATERIAL

    def test_자료를_안_올린_주차도_인터넷으로_답한다(self, offering, monkeypatch):
        """자료가 없으면 1단계는 일반 지식으로 답한다 — 출처 있는 답이 더 낫다."""
        called = self._wire(monkeypatch, _reply(content="아마 그럴 것입니다."))

        draft = answer_service.generate_answer(offering, "질문", 5, pages=None)

        assert called == [answer_service.DEFAULT_MODEL]
        assert draft["source"] == answer_service.SOURCE_WEB

    def test_1단계가_아예_실패하면_None이다(self, offering, monkeypatch):
        """모델 장애는 검색 장애이기도 하다. 억지로 답을 만들지 않는다."""
        called = self._wire(monkeypatch, "JSON이 아닙니다")

        draft = answer_service.generate_answer(offering, "질문", 5, pages=PAGES)

        assert draft is None
        assert called == []


class TestGroundingUnavailable:
    """검색 도구를 못 쓰면 **검색 없이라도 답한다.**

    실측: 같은 모델·같은 프롬프트로 도구 없이 부르면 200인데
    google_search를 붙이면 429 RESOURCE_EXHAUSTED가 온다. 무료 티어에서 검색
    그라운딩 할당량이 0이다(계획 B의 명시적 캐시 limit=0과 같은 모양).

    이때 1단계의 "자료에 없습니다"로 되돌아가면 사용자가 얻는 것이 없다. 검색은
    출처를 **더** 얹는 일이고, 자료 밖 질문에 답하는 것이 본래 목적이다.
    """

    def _blocked(self):
        return RuntimeError(
            "429 RESOURCE_EXHAUSTED. {'error': {'code': 429, "
            "'status': 'RESOURCE_EXHAUSTED'}}")

    def test_검색이_막히면_검색_없이_다시_부른다(self):
        from qna.services.websearch import ask

        tried = []

        def call(grounded):
            tried.append(grounded)
            if grounded:
                raise self._blocked()
            return SimpleNamespace(candidates=None, text="아는 대로 답하면 이렇습니다.",
                                   usage_metadata=None)

        text, sources, _usage = ask("질문", "gemini-3.1-flash-lite", call=call)

        assert tried == [True, False]
        assert text == "아는 대로 답하면 이렇습니다."
        assert sources == []          # 검색을 안 했으므로 출처를 지어내지 않는다

    def test_검색이_되면_출처를_붙인다(self):
        from qna.services.websearch import ask

        def call(grounded):
            assert grounded
            response = _grounding(("wikipedia.org", "https://example.test/a"))
            response.text = "검색으로 확인한 답입니다."
            response.usage_metadata = None
            return response

        text, sources, _usage = ask("질문", "gemini-3.1-flash-lite", call=call)

        assert text == "검색으로 확인한 답입니다."
        assert sources == [{"title": "wikipedia.org", "uri": "https://example.test/a"}]

    def test_검색과_무관한_실패는_숨기지_않는다(self):
        """제한시간 초과를 '검색이 막혔다'로 뭉개면 원인을 영영 못 찾는다."""
        from qna.services.websearch import ask

        tried = []

        def call(grounded):
            tried.append(grounded)
            raise RuntimeError("504 DEADLINE_EXCEEDED")

        with pytest.raises(RuntimeError):
            ask("질문", "gemini-3.1-flash-lite", call=call)
        assert tried == [True]        # 두 번 부르지 않는다

    def test_검색_없이_부른_것도_실패하면_예외를_낸다(self):
        from qna.services.websearch import ask

        def call(grounded):
            raise self._blocked() if grounded else RuntimeError("모델 자체가 죽었다")

        with pytest.raises(RuntimeError):
            ask("질문", "gemini-3.1-flash-lite", call=call)


class TestGroundingCooldown:
    """한 번 막힌 검색을 매번 다시 두드리지 않는다.

    실측: 막힌 검색 호출이 **5.5초**를 먹는다(SDK가 내부적으로 재시도한다).
    검색 없는 같은 호출은 2.5초다. 즉 매번 두드리면 자료 밖 질문마다 5.5초를
    버린다 — 실제로 첫 실측에서 한 질문이 12.3초 걸렸다.
    """

    # 쿨다운은 프로세스에 남는 상태다. conftest의 _no_real_llm이 매 테스트마다 지운다.

    def _call(self, tried, at):
        def call(grounded):
            tried.append(grounded)
            if grounded:
                raise RuntimeError("429 RESOURCE_EXHAUSTED")
            return SimpleNamespace(candidates=None, text="답", usage_metadata=None)
        return call

    def test_한_번_막히면_다음에는_건너뛴다(self):
        from qna.services.websearch import ask

        tried = []
        clock = lambda: 100.0                                   # noqa: E731

        ask("질문", "m", call=self._call(tried, 100.0), clock=clock)
        ask("질문", "m", call=self._call(tried, 100.0), clock=clock)

        assert tried == [True, False, False]     # 두 번째 요청은 두드리지 않는다

    def test_쿨다운이_지나면_다시_시도한다(self):
        """분당 제한이었을 수도 있다. 영구히 포기하면 될 것도 안 된다."""
        from qna.services.websearch import GROUNDING_COOLDOWN_S, ask

        tried = []
        now = [100.0]
        clock = lambda: now[0]                                  # noqa: E731

        ask("질문", "m", call=self._call(tried, 100.0), clock=clock)
        now[0] += GROUNDING_COOLDOWN_S + 1
        ask("질문", "m", call=self._call(tried, now[0]), clock=clock)

        assert tried == [True, False, True, False]

    def test_검색이_되면_쿨다운을_걸지_않는다(self):
        from qna.services.websearch import ask

        tried = []

        def call(grounded):
            tried.append(grounded)
            response = _grounding(("a.test", "https://example.test/a"))
            response.text, response.usage_metadata = "답", None
            return response

        ask("질문", "m", call=call, clock=lambda: 100.0)
        ask("질문", "m", call=call, clock=lambda: 100.0)

        assert tried == [True, True]


@pytest.mark.django_db
class TestWebAnswerWithoutSources:
    """검색이 막혀 출처가 없어도 답은 나가고, 자료 밖이라는 사실은 남는다."""

    def test_출처가_없어도_자료_밖_답으로_표시한다(self, offering, monkeypatch):
        monkeypatch.setenv("GEMINI_API_KEY", "test-key")
        monkeypatch.setenv("QNA_WEB_SEARCH", "1")
        monkeypatch.setattr(answer_service, "_call_model",
                            lambda prompt, model=None: _reply())
        monkeypatch.setattr(answer_service, "_call_web",
                            lambda prompt, model: ("아는 대로 답하면 이렇습니다.", []))

        draft = answer_service.generate_answer(offering, "질문", 5, pages=PAGES)

        assert draft["content"] == "아는 대로 답하면 이렇습니다."
        assert draft["source"] == answer_service.SOURCE_WEB
        assert draft["web_sources"] == []


class TestWebSearchEnabled:
    def test_기본값은_켜져_있다(self, monkeypatch):
        """사용자가 요청한 기능이다. 켜려면 설정을 해야 하는 기능은 안 켜진다."""
        from qna.services.websearch import enabled

        monkeypatch.delenv("QNA_WEB_SEARCH", raising=False)
        assert enabled() is True

    def test_0으로_끈다(self, monkeypatch):
        from qna.services.websearch import enabled

        monkeypatch.setenv("QNA_WEB_SEARCH", "0")
        assert enabled() is False


def test_모델의_출처_값과_서비스의_출처_값이_같다():
    """두 곳에 적힌 문자열이라 갈라지면 조용히 틀린다."""
    from qna.models import Answer

    assert Answer.Source.MATERIAL == answer_service.SOURCE_MATERIAL
    assert Answer.Source.WEB == answer_service.SOURCE_WEB
