"""OpenAI 어댑터 — 캐시 문턱을 다른 환경에서 재보기 위한 것.

**왜 붙이나.** §7-1의 결론이 "암묵 캐시 최소 토큰 문턱이 5,118~5,977 사이라
5주차(2,342토큰)는 0%였다"인데, 이 설명이 **한 업체에서만 확인된 상태**다.
OpenAI 문서상 자동 캐시 문턱은 1,024 토macro — 우리 두 주차 모두 그 위다.
같은 계층 구조·같은 프롬프트로 재보면 "계층화는 맞았고 못 걸린 건 크기 때문"을
증명할 수 있다.

**여기서 시험하는 건 배선이다.** 실제 hit ratio는 키가 있어야 나온다.
"""
import json

import pytest

from qna.services import openai_chat


class FakeResponse:
    def __init__(self, payload, status=200):
        self._payload = payload
        self.status_code = status
        self.text = json.dumps(payload)

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}: {self.text}")


def ok_payload(content="{}"):
    return {"choices": [{"message": {"content": content}}],
            "usage": {"prompt_tokens": 2342, "completion_tokens": 88,
                      "prompt_tokens_details": {"cached_tokens": 2048}}}


@pytest.fixture
def key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")


def spy_on(seen):
    def spy(url, json=None, headers=None, timeout=None):
        seen.update({"url": url, "body": json, "headers": headers, "timeout": timeout})
        return FakeResponse(ok_payload())
    return spy


class TestRouting:
    """모델 이름만 보고 업체를 정한다 — mercury와 같은 규칙이라야 호출부가 안 변한다."""

    @pytest.mark.parametrize("model,expected", [
        ("gpt-5.6", True), ("gpt-4.1-mini", True), ("gpt", True),
        ("gemini-3.1-flash-lite", False), ("mercury-2", False), ("", False),
    ])
    def test_gpt로_시작하면_이쪽으로_보낸다(self, model, expected):
        assert openai_chat.handles(model) is expected

    def test_answer가_gpt를_이_프로바이더로_넘긴다(self, monkeypatch, key):
        """분기가 answer.call_contents_raw 한 곳에만 있어야 한다."""
        from qna.services import answer

        called = {}

        def fake(contents, model, timeout_ms=None, **kw):
            called.update({"model": model})
            return "{}", {"prompt_tokens": 1, "cached_tokens": 0, "output_tokens": 1}

        monkeypatch.setattr(openai_chat, "call_contents", fake)
        answer.call_contents_raw([("text", "질문")], model="gpt-5.6")

        assert called["model"] == "gpt-5.6"

    def test_캐시_키를_프로바이더까지_넘긴다(self, monkeypatch, key):
        """관측 명령이 캐시 키를 주면 실제 요청까지 닿아야 한다."""
        from qna.services import answer

        seen = {}

        def fake(contents, model, timeout_ms=None, cache_key=None, schema=None):
            seen["cache_key"] = cache_key
            return "{}", {"prompt_tokens": 1, "cached_tokens": 0, "output_tokens": 1}

        monkeypatch.setattr(openai_chat, "call_contents", fake)
        answer.call_contents_raw([("text", "질문")], model="gpt-5.6",
                                 cache_key="class:2532:week:6")

        assert seen["cache_key"] == "class:2532:week:6"

    def test_키_확인도_모델_이름으로_갈린다(self, monkeypatch):
        """30문항을 다 태우고 나서 키가 없다는 걸 알면 낭비다."""
        from qna.services import answer

        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
            answer.check_credentials("gpt-5.6")


class TestCall:
    def test_답변_텍스트와_사용량을_돌려준다(self, key):
        body = json.dumps({"answer": "그렇습니다.", "evidence_page": 3,
                           "evidence_quote": "힙의 높이는 log n"}, ensure_ascii=False)

        text, usage = openai_chat.call_contents(
            [("text", "질문입니다")], model="gpt-5.6",
            post=lambda *a, **k: FakeResponse(ok_payload(body)))

        assert json.loads(text)["evidence_page"] == 3
        assert usage == {"prompt_tokens": 2342, "cached_tokens": 2048, "output_tokens": 88}

    def test_캐시된_토큰을_읽는다(self, key):
        """이 값이 이 실험의 전부다. 못 읽으면 잴 것이 없다."""
        _text, usage = openai_chat.call_contents(
            [("text", "질문")], model="gpt-5.6",
            post=lambda *a, **k: FakeResponse({
                "choices": [{"message": {"content": "{}"}}],
                "usage": {"prompt_tokens": 5977,
                          "prompt_tokens_details": {"cached_tokens": 3910}}}))

        assert usage["prompt_tokens"] == 5977
        assert usage["cached_tokens"] == 3910

    def test_사용량_필드가_없어도_터지지_않는다(self, key):
        """관측이 본 기능을 터뜨리면 안 된다 — mercury·gemini와 같은 판단."""
        _text, usage = openai_chat.call_contents(
            [("text", "질문")], model="gpt-5.6",
            post=lambda *a, **k: FakeResponse({"choices": [{"message": {"content": "{}"}}]}))

        assert usage == {"prompt_tokens": 0, "cached_tokens": 0, "output_tokens": 0}

    def test_구조화_출력을_요청한다(self, key):
        seen = {}
        openai_chat.call_contents([("text", "질문")], model="gpt-5.6", post=spy_on(seen))

        fmt = seen["body"]["response_format"]
        assert fmt["type"] == "json_schema"
        assert fmt["json_schema"]["strict"] is True
        assert fmt["json_schema"]["schema"]["properties"]["evidence_quote"]["type"] == "string"

    def test_키를_Bearer로_보낸다(self, key):
        seen = {}
        openai_chat.call_contents([("text", "질문")], model="gpt-5.6", post=spy_on(seen))
        assert seen["headers"]["Authorization"] == "Bearer sk-test"

    def test_텍스트_조각을_하나로_이어_보낸다(self, key):
        seen = {}
        openai_chat.call_contents([("text", "앞부분 "), ("text", "뒷부분")],
                                  model="gpt-5.6", post=spy_on(seen))
        assert seen["body"]["messages"] == [{"role": "user", "content": "앞부분 뒷부분"}]

    def test_기본_주소를_바꿀_수_있다(self, key, monkeypatch):
        monkeypatch.setenv("OPENAI_BASE_URL", "https://example.test/v1/")
        seen = {}
        openai_chat.call_contents([("text", "질문")], model="gpt-5.6", post=spy_on(seen))
        assert seen["url"] == "https://example.test/v1/chat/completions"

    def test_PDF는_받지_않는다고_분명히_말한다(self, key):
        """조용히 텍스트만 보내면 '자료 원본 동봉'으로 기록돼 비교가 거짓이 된다."""
        with pytest.raises(ValueError, match="PDF"):
            openai_chat.call_contents([("text", "질문"), ("pdf", b"%PDF")],
                                      model="gpt-5.6", post=lambda *a, **k: None)

    def test_키가_없으면_부르기_전에_알려준다(self, monkeypatch):
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
            openai_chat.call_contents([("text", "질문")], model="gpt-5.6",
                                      post=lambda *a, **k: None)


class TestCacheKey:
    """prompt_cache_key — 같은 앞부분을 쓰는 요청을 같은 캐시로 보낸다.

    우리 계층 구조에서 1~3층(전역·수업·주차+자료)은 같은 수업·같은 주차면
    글자까지 같다. 그래서 이 키가 우리 설계와 바로 맞물린다.
    """

    def test_주면_함께_보낸다(self, key):
        seen = {}
        openai_chat.call_contents([("text", "질문")], model="gpt-5.6",
                                  post=spy_on(seen), cache_key="class:2532:week:6")
        assert seen["body"]["prompt_cache_key"] == "class:2532:week:6"

    def test_안_주면_보내지_않는다(self, key):
        """빈 키를 보내면 관계없는 요청이 한 캐시로 몰린다."""
        seen = {}
        openai_chat.call_contents([("text", "질문")], model="gpt-5.6", post=spy_on(seen))
        assert "prompt_cache_key" not in seen["body"]
