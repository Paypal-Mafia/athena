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
    monkeypatch.setattr(answer_service, "_call_model", lambda prompt: _reply())

    draft = answer_service.generate_answer(offering, "질문", 3, pages=MATERIAL)

    assert draft["content"] == "답변입니다."
    assert draft["evidence_page"] == 2
    assert draft["evidence_quote"] == "우선순위 큐를 무순리스트로 구현"


@pytest.mark.django_db
def test_blank_answer_becomes_none(offering, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(answer_service, "_call_model", lambda prompt: _reply(answer="   "))

    assert answer_service.generate_answer(offering, "질문", 3) is None


@pytest.mark.django_db
def test_malformed_json_becomes_none(offering, monkeypatch):
    """구조화 출력이 깨지면 답변을 만들지 않는다 — 반쪽 답변을 저장하지 않는다."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(answer_service, "_call_model", lambda prompt: "설명만 있고 JSON이 아님")

    assert answer_service.generate_answer(offering, "질문", 3) is None


@pytest.mark.django_db
def test_page_zero_means_no_evidence(offering, monkeypatch):
    """자료에 근거가 없을 때 모델은 page 0을 준다. 답변은 살리고 근거만 비운다."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(
        answer_service, "_call_model",
        lambda prompt: _reply(answer="자료에 없습니다.", evidence_page=0, evidence_quote=""),
    )

    draft = answer_service.generate_answer(offering, "질문", 3, pages=MATERIAL)

    assert draft["content"] == "자료에 없습니다."
    assert draft["evidence_page"] is None
    assert draft["evidence_quote"] == ""


@pytest.mark.django_db
def test_evidence_dropped_when_page_not_in_material(offering, monkeypatch):
    """모델이 없는 페이지를 가리키면 근거로 인정하지 않는다."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(answer_service, "_call_model", lambda prompt: _reply(evidence_page=99))

    draft = answer_service.generate_answer(offering, "질문", 3, pages=MATERIAL)

    assert draft["content"] == "답변입니다."
    assert draft["evidence_page"] is None


def test_prompt_building_errors_are_not_masked(monkeypatch):
    """프롬프트 구성 오류(호출부 버그)는 LLM 실패로 위장되지 않고 전파된다."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    with pytest.raises(AttributeError):
        answer_service.generate_answer(None, "질문", 3)
