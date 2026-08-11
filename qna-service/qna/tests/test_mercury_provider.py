"""Mercury(Inception Labs) diffusion LM 어댑터 — 계획 D.

**왜 이걸 키도 없이 붙여두나.** 계획 D의 관문 셋 중 첫째가 "무엇에 접근
가능한가"였고, Gemini 쪽은 모델 58종 전체에 diffusion이 없어 막혔다. Mercury가
유일하게 상용으로 굴러가는 dLLM이고 **OpenAI 호환 API**라, 키가 생기는 순간
`evaluate --model mercury-2` 한 줄로 같은 30문항·6지표 비교가 돌아가게 해둔다.

여기서 시험하는 건 배선이다. 진짜 관문은 키가 생겨야 열린다:
  1. 구조화 출력 — response_format이 우리 스키마를 받아주는가 (안 되면 즉시 탈락)
  2. 원문 복사 정확도 — 병렬 디코딩이 인용을 그대로 옮기는가 (성립률로 판정)
  3. 6천 토큰 입력을 감당하는가
"""
import json

import pytest

from qna.services import mercury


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
            "usage": {"prompt_tokens": 5100, "completion_tokens": 120,
                      "prompt_tokens_details": {"cached_tokens": 2000}}}


class TestJsonSchema:
    """Gemini 스타일 스키마를 표준 JSON Schema로 옮긴다 — 관문 1의 준비."""

    def test_타입_이름을_소문자로_옮긴다(self):
        converted = mercury.to_json_schema(
            {"type": "OBJECT", "properties": {"answer": {"type": "STRING"}},
             "required": ["answer"]})

        assert converted["type"] == "object"
        assert converted["properties"]["answer"]["type"] == "string"

    def test_설명과_필수_항목을_지킨다(self):
        converted = mercury.to_json_schema(
            {"type": "OBJECT",
             "properties": {"page": {"type": "INTEGER", "description": "근거 페이지"}},
             "required": ["page"]})

        assert converted["required"] == ["page"]
        assert converted["properties"]["page"]["description"] == "근거 페이지"

    def test_엄격_모드에_필요한_것을_붙인다(self):
        """strict json_schema는 추가 속성 금지를 요구한다. 없으면 요청이 거부된다."""
        converted = mercury.to_json_schema({"type": "OBJECT", "properties": {}})
        assert converted["additionalProperties"] is False

    def test_우리_답변_스키마가_그대로_변환된다(self):
        from qna.services.answer import RESPONSE_SCHEMA

        converted = mercury.to_json_schema(RESPONSE_SCHEMA)
        # evidence_week는 크로스위크 재질문에서만 쓰이지만 **required에 있어야 한다.**
        # call_contents가 "strict": True로 보내는데, strict 모드는 properties의 모든
        # 키가 required에 있을 것을 요구한다 — 빠지면 이 스키마를 쓰는 요청이 통째로
        # 400이 된다(크로스위크만이 아니라 평시 경로까지). 이전 판은 required에
        # 없는 것을 단언해 그 깨진 모양을 규격으로 굳히고 있었다.
        assert set(converted["properties"]) == {
            "answer", "evidence_page", "evidence_quote", "evidence_week"}
        assert converted["properties"]["evidence_page"]["type"] == "integer"
        assert set(converted["required"]) == set(converted["properties"])


class TestCall:
    def test_답변_텍스트와_사용량을_돌려준다(self, monkeypatch):
        monkeypatch.setenv("INCEPTION_API_KEY", "test-key")
        body = json.dumps({"answer": "그렇습니다.", "evidence_page": 3,
                           "evidence_quote": "힙의 높이는 log n"}, ensure_ascii=False)

        text, usage = mercury.call_contents(
            [("text", "질문입니다")], model="mercury-2",
            post=lambda *a, **k: FakeResponse(ok_payload(body)))

        assert json.loads(text)["evidence_page"] == 3
        assert usage == {"prompt_tokens": 5100, "cached_tokens": 2000, "output_tokens": 120}

    def test_구조화_출력을_요청한다(self, monkeypatch):
        """관문 1. 이걸 안 보내면 파싱이 무너지고 평가가 통째로 못 쓰게 된다."""
        monkeypatch.setenv("INCEPTION_API_KEY", "test-key")
        seen = {}

        def spy(url, json=None, headers=None, timeout=None):
            seen.update({"url": url, "body": json, "headers": headers})
            return FakeResponse(ok_payload())

        mercury.call_contents([("text", "질문")], model="mercury-2", post=spy)

        fmt = seen["body"]["response_format"]
        assert fmt["type"] == "json_schema"
        assert fmt["json_schema"]["strict"] is True
        assert fmt["json_schema"]["schema"]["properties"]["evidence_quote"]["type"] == "string"

    def test_스키마를_주면_그것을_보낸다(self, monkeypatch):
        """줄 고르기 인용은 받을 것이 다르다 — 기본 스키마를 덮어쓸 자리가 있어야 한다."""
        monkeypatch.setenv("INCEPTION_API_KEY", "test-key")
        seen = {}

        def spy(url, json=None, headers=None, timeout=None):
            seen.update({"body": json})
            return FakeResponse(ok_payload())

        mercury.call_contents(
            [("text", "질문")], model="mercury-2", post=spy,
            schema={"type": "OBJECT",
                    "properties": {"evidence_first_line": {"type": "INTEGER"}},
                    "required": ["evidence_first_line"]})

        sent = seen["body"]["response_format"]["json_schema"]["schema"]["properties"]
        assert "evidence_first_line" in sent
        assert "evidence_quote" not in sent, "기본 스키마가 남아 있으면 덮어쓴 게 아니다"

    def test_키를_Bearer로_보낸다(self, monkeypatch):
        monkeypatch.setenv("INCEPTION_API_KEY", "test-key")
        seen = {}

        def spy(url, json=None, headers=None, timeout=None):
            seen.update(headers)
            return FakeResponse(ok_payload())

        mercury.call_contents([("text", "질문")], model="mercury-2", post=spy)
        assert seen["Authorization"] == "Bearer test-key"

    def test_텍스트_조각을_하나로_이어_보낸다(self, monkeypatch):
        monkeypatch.setenv("INCEPTION_API_KEY", "test-key")
        seen = {}

        def spy(url, json=None, headers=None, timeout=None):
            seen.update(json)
            return FakeResponse(ok_payload())

        mercury.call_contents([("text", "앞부분 "), ("text", "뒷부분")],
                              model="mercury-2", post=spy)

        assert seen["messages"] == [{"role": "user", "content": "앞부분 뒷부분"}]

    def test_추론_강도를_지정하면_함께_보낸다(self, monkeypatch):
        """속도가 이 모델의 주장이라, 무엇을 기준으로 쟀는지가 결과를 좌우한다."""
        monkeypatch.setenv("INCEPTION_API_KEY", "test-key")
        monkeypatch.setenv("MERCURY_REASONING_EFFORT", "low")
        seen = {}

        def spy(url, json=None, headers=None, timeout=None):
            seen.update(json)
            return FakeResponse(ok_payload())

        mercury.call_contents([("text", "질문")], model="mercury-2", post=spy)
        assert seen["reasoning_effort"] == "low"

    def test_지정하지_않으면_보내지_않는다(self, monkeypatch):
        """모델의 기본값을 우리가 임의로 덮어쓰면 그것도 편향이다."""
        monkeypatch.setenv("INCEPTION_API_KEY", "test-key")
        monkeypatch.delenv("MERCURY_REASONING_EFFORT", raising=False)
        seen = {}

        def spy(url, json=None, headers=None, timeout=None):
            seen.update(json)
            return FakeResponse(ok_payload())

        mercury.call_contents([("text", "질문")], model="mercury-2", post=spy)
        assert "reasoning_effort" not in seen

    def test_사용량_필드가_없어도_터지지_않는다(self, monkeypatch):
        monkeypatch.setenv("INCEPTION_API_KEY", "test-key")
        text, usage = mercury.call_contents(
            [("text", "질문")], model="mercury-2",
            post=lambda *a, **k: FakeResponse({"choices": [{"message": {"content": "{}"}}]}))

        assert usage == {"prompt_tokens": 0, "cached_tokens": 0, "output_tokens": 0}

    def test_PDF는_받지_않는다고_분명히_말한다(self, monkeypatch):
        """조용히 텍스트만 보내면 '자료 원본 동봉'으로 기록돼 비교가 거짓이 된다."""
        monkeypatch.setenv("INCEPTION_API_KEY", "test-key")
        with pytest.raises(ValueError, match="PDF"):
            mercury.call_contents([("text", "질문"), ("pdf", b"%PDF")],
                                  model="mercury-2", post=lambda *a, **k: None)

    def test_키가_없으면_바로_알려준다(self, monkeypatch):
        monkeypatch.delenv("INCEPTION_API_KEY", raising=False)
        with pytest.raises(RuntimeError, match="INCEPTION_API_KEY"):
            mercury.call_contents([("text", "질문")], model="mercury-2",
                                  post=lambda *a, **k: None)


class TestRouting:
    """모델 이름만 보고 어느 업체로 갈지 정한다 — 호출부는 몰라도 된다."""

    @pytest.mark.parametrize("model,expected", [
        ("mercury-2", True), ("mercury", True), ("mercury-coder", True),
        ("gemini-3.1-flash-lite", False), ("gemini-3.6-flash", False),
    ])
    def test_mercury로_시작하면_이쪽으로_보낸다(self, model, expected):
        assert mercury.handles(model) is expected
