"""AI 답변 생성 — 이 파일이 LLM과 닿는 유일한 지점이다.

기존 nlu.py의 function calling 방식은 쓰지 않는다. 인텐트 목록이 정해진 위치
안내와 달리 자유 질의응답이라, 수업 컨텍스트를 프롬프트에 넣고 모델이 직접
답하게 한다.

주차 강의자료가 있으면 **전문을 프롬프트에 넣는다.** 한 주차가 수천 자라
검색·청킹이 필요한 크기가 아니고, 전문을 넣어야 모델이 근거 페이지를 스스로
고를 수 있다. 답변과 함께 근거 페이지·인용문을 구조화 출력으로 받아, 화면이
자료 위에 근거를 칠할 수 있게 한다.

룰 기반 폴백은 만들지 않는다. 자유 질의응답은 정규식·사전 매칭으로 대체할
방법이 없고, 억지 폴백은 틀린 답을 그럴듯하게 내놓아 오히려 해롭다. 키가
없거나 호출이 실패하면 None을 돌려주고, 호출부가 Answer를 만들지 않는다.
"""
import json
import logging
import os

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-3.1-flash-lite"

# 프롬프트에 싣는 이전 문답의 최대 개수. 자료만으로 이미 2,400 토큰이라
# 이력이 쌓이는 만큼 응답이 느려지고 비용이 는다.
MAX_HISTORY_TURNS = 6

# 답변·근거를 한 번에 받는다. 근거가 없으면 page 0 / quote 빈 문자열로 온다.
RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "answer": {"type": "STRING", "description": "학생에게 보여줄 답변"},
        "evidence_page": {"type": "INTEGER", "description": "근거가 있는 페이지 번호. 없으면 0"},
        "evidence_quote": {
            "type": "STRING",
            "description": "자료에서 연속으로 이어진 한 구간을 그대로 복사한 60자 이내 문장",
        },
    },
    "required": ["answer", "evidence_page", "evidence_quote"],
}

# 이 규칙이 없으면 모델이 자료의 떨어진 두 곳을 이어붙여 인용한다. 그러면 그
# 인용문이 자료 어디에도 없어서 하이라이트가 실패한다 — 실측에서 성립률이
# 3건 중 1건까지 떨어졌고, 이 문구를 넣은 뒤 6건 중 6건이 됐다.
_QUOTE_RULES = (
    "evidence_quote 규칙 (엄격히 지킬 것):\n"
    "- 자료에서 연속으로 이어진 한 구간만 복사한다. 떨어진 두 곳을 이어붙이지 않는다.\n"
    "- 자료에 적힌 글자를 그대로 옮긴다. 요약·재구성·표기 수정·항목 병합을 하지 않는다.\n"
    "- 60자 이내로, 질문에 가장 직접적으로 답하는 한 문장을 고른다.\n"
    "- 자료에 근거가 없으면 evidence_page를 0, evidence_quote를 빈 문자열로 둔다.\n"
)


def _history_block(history):
    """이전 문답을 시간순으로 적은 블록. 이력이 없으면 빈 문자열.

    후속 질문("그럼 왜 O(n)이야?")은 앞 문답 없이는 뜻이 통하지 않는다. 다만
    자료만으로도 이미 2,400 토큰이라 이력을 무한정 넣으면 프롬프트가 커지고
    응답이 느려진다 — 최근 MAX_HISTORY_TURNS턴만 싣는다.
    """
    if not history:
        return ""
    recent = list(history)[-MAX_HISTORY_TURNS:]
    turns = "\n".join(f"학생: {question}\n답변: {answer}" for question, answer in recent)
    return (
        "아래는 같은 수업에서 방금까지 주고받은 이전 대화입니다. "
        "지금 질문이 이 맥락을 이어받을 수 있습니다.\n\n"
        f"=== 이전 대화 ===\n{turns}\n=== 끝 ===\n\n"
    )


def build_prompt(class_offering, question_text, week, pages=None, history=None):
    header = (
        f"'{class_offering.name}' 수업({class_offering.professor} 교수, "
        f"{class_offering.dept} 개설, {week}주차)을 듣는 학생의 질문에 답하세요. "
        f"확실하지 않으면 모른다고 답하고 추측하지 마세요.\n\n"
    )
    if not pages:
        return header + _QUOTE_RULES + "\n" + _history_block(history) + f"질문: {question_text}"

    material = "\n\n".join(f"[p.{number}]\n{text}"
                           for number, text in sorted(pages.items()) if text)
    return (
        header
        + "아래는 이 주차의 강의자료 전문입니다. 반드시 이 자료에 근거해 답하고, "
          "자료에 없는 내용은 모른다고 답하세요.\n\n"
        + _QUOTE_RULES
        + f"\n=== 강의자료 ===\n{material}\n=== 끝 ===\n\n"
        + _history_block(history)
        + f"질문: {question_text}"
    )


def _call_model(prompt):
    """실제 LLM 호출. 테스트는 이 함수를 monkeypatch로 갈아끼운다."""
    from google import genai
    from google.genai import types

    client = genai.Client(
        api_key=os.environ["GEMINI_API_KEY"],
        http_options={"timeout": 30_000},  # ms — 상류가 멈춰도 워커를 30초 이상 붙잡지 않는다
    )
    response = client.models.generate_content(
        model=os.environ.get("QNA_MODEL", DEFAULT_MODEL),
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=RESPONSE_SCHEMA,
        ),
    )
    return response.text or ""


def generate_answer(class_offering, question_text, week, pages=None, history=None):
    """{"content", "evidence_page", "evidence_quote"} 또는 None.

    LLM 호출 실패는 예외를 밖으로 던지지 않는다. 프롬프트 구성 단계의 오류는
    호출부 버그이므로 그대로 전파된다 — LLM 장애로 위장되면 디버깅이 안 된다.
    """
    if not os.environ.get("GEMINI_API_KEY"):
        logger.info("GEMINI_API_KEY가 없어 답변을 생성하지 않는다.")
        return None

    prompt = build_prompt(class_offering, question_text, week, pages, history)
    try:
        raw = _call_model(prompt)
    except Exception:
        logger.exception("답변 생성 실패 — 질문만 저장한다.")
        return None

    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        # 구조화 출력이 깨졌다. 반쪽 답변을 저장하느니 답변을 만들지 않는다.
        logger.warning("모델 응답이 JSON이 아니다 — 답변을 만들지 않는다.")
        return None
    if not isinstance(data, dict):
        return None

    content = str(data.get("answer") or "").strip()
    if not content:
        return None

    page = data.get("evidence_page") or 0
    quote = str(data.get("evidence_quote") or "").strip()
    # 자료에 없는 페이지를 가리키면 근거로 인정하지 않는다. 페이지 없는 인용문도
    # 화면에서 칠할 곳이 없으므로 함께 버린다.
    if not pages or page not in pages:
        page, quote = None, ""

    return {"content": content, "evidence_page": page, "evidence_quote": quote}
