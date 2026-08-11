import json

import pytest

from qna.services import answer as answer_service

MATERIAL = {
    1: "우선순위 큐 ADT",
    2: "선택 정렬(selection-sort)\n우선순위 큐를 무순리스트로 구현",
}


def _reply(**fields):
    """모델이 돌려주는 JSON 문자열."""
    payload = {"answer": "답변입니다.", "evidence_page": 2,
               "evidence_quote": "우선순위 큐를 무순리스트로 구현"}
    payload.update(fields)
    return json.dumps(payload, ensure_ascii=False)


# ── 프롬프트 ─────────────────────────────────────────────────

@pytest.mark.django_db
def test_prompt_carries_class_context(offering):
    prompt = answer_service.build_prompt(offering, "중간고사 범위가 어디까지인가요?", 7)

    assert "세종인을위한전공탐색" in prompt
    assert "김효숙" in prompt
    assert "컴퓨터공학과" in prompt
    assert "7주차" in prompt
    assert "중간고사 범위가 어디까지인가요?" in prompt
    assert "모른다" in prompt   # 추측 금지 지시가 들어있어야 한다


@pytest.mark.django_db
def test_prompt_embeds_material_with_page_markers(offering):
    """모델이 근거 페이지를 스스로 고르려면 페이지 번호가 본문에 붙어 있어야 한다."""
    prompt = answer_service.build_prompt(offering, "질문", 5, pages=MATERIAL)

    assert "[p.1]" in prompt and "[p.2]" in prompt
    assert "우선순위 큐를 무순리스트로 구현" in prompt


@pytest.mark.django_db
def test_prompt_with_material_forbids_merging_quotes(offering):
    """인용 규칙이 없으면 모델이 떨어진 두 곳을 이어붙여 하이라이트가 깨진다.
    실측에서 성립률이 1/3까지 떨어졌던 원인이다."""
    prompt = answer_service.build_prompt(offering, "질문", 5, pages=MATERIAL)

    assert "연속" in prompt      # 연속된 한 구간만 인용하라
    assert "이어붙이지" in prompt  # 떨어진 곳 병합 금지


@pytest.mark.django_db
def test_prompt_without_material_says_so(offering):
    """자료가 없으면 모델이 자료를 인용한 척하면 안 된다."""
    prompt = answer_service.build_prompt(offering, "질문", 5)

    assert "강의자료" not in prompt.split("질문:")[0] or "없" in prompt


# ── 대화 이력 ────────────────────────────────────────────────

HISTORY = [
    ("선택 정렬이 왜 O(n^2)인가요?", "removeMin을 n회 하기 때문입니다."),
    ("그럼 삽입 정렬은요?", "삽입 쪽이 O(n)씩 듭니다."),
]


@pytest.mark.django_db
def test_prompt_carries_earlier_turns(offering):
    """후속 질문("그럼 왜 O(n)이야?")은 앞 문답 없이는 뜻이 통하지 않는다."""
    prompt = answer_service.build_prompt(offering, "그럼 왜 O(n)이야?", 5,
                                         pages=MATERIAL, history=HISTORY)

    assert "선택 정렬이 왜 O(n^2)인가요?" in prompt
    assert "removeMin을 n회 하기 때문입니다." in prompt
    assert "그럼 삽입 정렬은요?" in prompt


@pytest.mark.django_db
def test_history_keeps_chronological_order(offering):
    """순서가 뒤집히면 모델이 "그럼"이 무엇을 받는지 잘못 읽는다."""
    prompt = answer_service.build_prompt(offering, "질문", 5, history=HISTORY)

    assert prompt.index("선택 정렬이 왜") < prompt.index("그럼 삽입 정렬은요?")


@pytest.mark.django_db
def test_current_question_comes_after_history(offering):
    """지금 묻는 것이 이력에 섞이면 모델이 이미 답한 질문으로 취급한다."""
    prompt = answer_service.build_prompt(offering, "지금 묻는 것", 5, history=HISTORY)

    assert prompt.index("그럼 삽입 정렬은요?") < prompt.index("지금 묻는 것")


@pytest.mark.django_db
def test_history_is_capped_to_recent_turns(offering):
    """자료만 2,400 토큰이다. 이력이 무한정 쌓이면 프롬프트가 커지고 느려진다."""
    long_history = [(f"질문{i}", f"답변{i}") for i in range(20)]

    prompt = answer_service.build_prompt(offering, "지금", 5, history=long_history)

    assert "질문19" in prompt      # 최근 것은 남는다
    assert "질문0" not in prompt   # 오래된 것은 잘린다


@pytest.mark.django_db
def test_no_history_prompt_is_unchanged(offering):
    """첫 질문에는 대화 안내가 붙지 않는다 — 없는 맥락을 있는 척하면 안 된다."""
    prompt = answer_service.build_prompt(offering, "질문", 5)

    assert "이전 대화" not in prompt


# ── 생성 ────────────────────────────────────────────────────

@pytest.mark.django_db
def test_returns_none_without_api_key(offering, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    assert answer_service.generate_answer(offering, "질문", 3) is None


@pytest.mark.django_db
def test_returns_none_when_llm_call_raises(offering, monkeypatch):
    """LLM이 죽어도 예외를 밖으로 던지지 않는다. 질문 저장 경로가 살아야 한다."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    def explode(*args, **kwargs):
        raise RuntimeError("네트워크 실패")

    monkeypatch.setattr(answer_service, "_call_model", explode)

    assert answer_service.generate_answer(offering, "질문", 3) is None


@pytest.mark.django_db
def test_returns_content_and_evidence(offering, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(answer_service, "_call_model", lambda prompt, model=None: _reply())

    draft = answer_service.generate_answer(offering, "질문", 3, pages=MATERIAL)

    assert draft["content"] == "답변입니다."
    assert draft["evidence_page"] == 2
    assert draft["evidence_quote"] == "우선순위 큐를 무순리스트로 구현"


@pytest.mark.django_db
def test_blank_answer_becomes_none(offering, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(answer_service, "_call_model", lambda prompt, model=None: _reply(answer="   "))

    assert answer_service.generate_answer(offering, "질문", 3) is None


@pytest.mark.django_db
def test_malformed_json_becomes_none(offering, monkeypatch):
    """구조화 출력이 깨지면 답변을 만들지 않는다 — 반쪽 답변을 저장하지 않는다."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(answer_service, "_call_model", lambda prompt, model=None: "설명만 있고 JSON이 아님")

    assert answer_service.generate_answer(offering, "질문", 3) is None


@pytest.mark.django_db
def test_page_zero_means_no_evidence(offering, monkeypatch):
    """자료에 근거가 없을 때 모델은 page 0을 준다. 답변은 살리고 근거만 비운다."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(
        answer_service, "_call_model",
        lambda prompt, model=None: _reply(answer="자료에 없습니다.", evidence_page=0,
                                          evidence_quote=""),
    )

    draft = answer_service.generate_answer(offering, "질문", 3, pages=MATERIAL)

    assert draft["content"] == "자료에 없습니다."
    assert draft["evidence_page"] is None
    assert draft["evidence_quote"] == ""


@pytest.mark.django_db
def test_evidence_dropped_when_page_not_in_material(offering, monkeypatch):
    """모델이 없는 페이지를 가리키면 근거로 인정하지 않는다."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(answer_service, "_call_model", lambda prompt, model=None: _reply(evidence_page=99))

    draft = answer_service.generate_answer(offering, "질문", 3, pages=MATERIAL)

    assert draft["content"] == "답변입니다."
    assert draft["evidence_page"] is None


def test_prompt_building_errors_are_not_masked(monkeypatch):
    """프롬프트 구성 오류(호출부 버그)는 LLM 실패로 위장되지 않고 전파된다."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    with pytest.raises(AttributeError):
        answer_service.generate_answer(None, "질문", 3)


class TestSchemaPassthrough:
    """심판이 자기 스키마로 답할 수 있어야 한다.

    조용히 RESPONSE_SCHEMA가 쓰이면 심판이 answer/evidence_page 모양으로 답하고,
    충실도 지표는 아무 값도 못 얻는다.
    """

    def test_스키마를_주면_어댑터까지_넘어간다(self, monkeypatch):
        from qna.services import answer

        seen = {}

        def fake(contents, model, timeout_ms=60_000, post=None, schema=None):
            seen["schema"] = schema
            return "{}", {}

        monkeypatch.setattr("qna.services.mercury.call_contents", fake)
        answer.call_model_raw("질문", model="mercury-2", schema={"type": "OBJECT"})

        assert seen["schema"] == {"type": "OBJECT"}

    def test_Gemini_분기에_스키마를_주면_그대로_넘어간다(self, monkeypatch):
        """QNA_JUDGE_MODEL 기본값이 Gemini라, 제품의 심판이 실제로 타는 경로가 이거다.

        mercury 경로만 확인하고 Gemini 분기를 안 보면, 심판이 정작 부르는 코드는
        커버리지 없이 넘어간다.
        """
        from google import genai

        from qna.services import answer

        seen = {}
        monkeypatch.setenv("GEMINI_API_KEY", "test-key")

        class _FakeModels:
            def generate_content(self, *, model, contents, config):
                seen["response_schema"] = config.response_schema
                return _FakeResponse()

        class _FakeClient:
            def __init__(self, **kwargs):
                self.models = _FakeModels()

        class _FakeResponse:
            text = "{}"
            usage_metadata = None

        monkeypatch.setattr(genai, "Client", _FakeClient)

        schema = {"type": "OBJECT", "properties": {"present": {"type": "ARRAY"}}}
        answer.call_model_raw("질문", model="gemini-3.1-flash-lite", schema=schema)

        assert seen["response_schema"] == schema

    def test_Gemini_분기에_스키마를_안_주면_기본_스키마가_쓰인다(self, monkeypatch):
        """켜지 않으면 동작이 조금도 안 바뀐다 — 답변 경로가 이 인자를 안 쓴다."""
        from google import genai

        from qna.services import answer

        seen = {}
        monkeypatch.setenv("GEMINI_API_KEY", "test-key")

        class _FakeModels:
            def generate_content(self, *, model, contents, config):
                seen["response_schema"] = config.response_schema
                return _FakeResponse()

        class _FakeClient:
            def __init__(self, **kwargs):
                self.models = _FakeModels()

        class _FakeResponse:
            text = "{}"
            usage_metadata = None

        monkeypatch.setattr(genai, "Client", _FakeClient)

        answer.call_model_raw("질문", model="gemini-3.1-flash-lite")

        # schema=None이면 어댑터가 스스로 RESPONSE_SCHEMA로 되돌린다 — 원본은 하나다.
        assert seen["response_schema"] == answer.RESPONSE_SCHEMA
