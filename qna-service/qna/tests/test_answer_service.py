import pytest

from qna.services import answer as answer_service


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
def test_returns_stripped_text_on_success(offering, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(answer_service, "_call_model", lambda prompt: "  답변입니다.  ")

    assert answer_service.generate_answer(offering, "질문", 3) == "답변입니다."


@pytest.mark.django_db
def test_blank_model_output_becomes_none(offering, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(answer_service, "_call_model", lambda prompt: "   ")

    assert answer_service.generate_answer(offering, "질문", 3) is None


def test_prompt_building_errors_are_not_masked(monkeypatch):
    """프롬프트 구성 오류(호출부 버그)는 LLM 실패로 위장되지 않고 전파된다."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    with pytest.raises(AttributeError):
        answer_service.generate_answer(None, "질문", 3)
