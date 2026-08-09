"""AI 답변 생성 — 이 파일이 LLM과 닿는 유일한 지점이다.

기존 nlu.py의 function calling 방식은 쓰지 않는다. 인텐트 목록이 정해진 위치
안내와 달리 자유 질의응답이라, 수업 컨텍스트를 프롬프트에 넣고 모델이 직접
답하게 한다.

룰 기반 폴백은 만들지 않는다. 자유 질의응답은 정규식·사전 매칭으로 대체할
방법이 없고, 억지 폴백은 틀린 답을 그럴듯하게 내놓아 오히려 해롭다. 키가
없거나 호출이 실패하면 None을 돌려주고, 호출부가 Answer를 만들지 않는다.
"""
import logging
import os

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-3.1-flash-lite"


def build_prompt(class_offering, question_text, week):
    return (
        f"'{class_offering.name}' 수업({class_offering.professor} 교수, "
        f"{class_offering.dept} 개설, {week}주차)을 듣는 학생의 질문에 답하세요. "
        f"확실하지 않으면 모른다고 답하고 추측하지 마세요.\n\n"
        f"질문: {question_text}"
    )


def _call_model(prompt):
    """실제 LLM 호출. 테스트는 이 함수를 monkeypatch로 갈아끼운다."""
    from google import genai

    client = genai.Client(
        api_key=os.environ["GEMINI_API_KEY"],
        http_options={"timeout": 30_000},  # ms — 상류가 멈춰도 워커를 30초 이상 붙잡지 않는다
    )
    response = client.models.generate_content(
        model=os.environ.get("QNA_MODEL", DEFAULT_MODEL),
        contents=prompt,
    )
    return response.text or ""


def generate_answer(class_offering, question_text, week):
    """답변 문자열 또는 None. LLM 호출 실패는 예외를 밖으로 던지지 않는다.

    프롬프트 구성 단계의 오류는 호출부 버그이므로 그대로 전파된다 —
    LLM 장애로 위장되면 디버깅이 안 된다.
    """
    if not os.environ.get("GEMINI_API_KEY"):
        logger.info("GEMINI_API_KEY가 없어 답변을 생성하지 않는다.")
        return None
    prompt = build_prompt(class_offering, question_text, week)
    try:
        text = _call_model(prompt)
    except Exception:
        logger.exception("답변 생성 실패 — 질문만 저장한다.")
        return None
    return text.strip() or None
