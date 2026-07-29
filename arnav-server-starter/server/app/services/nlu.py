"""LLM function calling NLU (Gemini Interactions API, google-genai SDK).
실패·키 없음 -> None 반환 -> 라우터가 룰 폴백으로 전환. 질의당 LLM 호출 1회,
응답 문장은 resolvers의 템플릿 사용 (재호출 금지, §7.1)."""
import logging
import os

from . import resolvers

logger = logging.getLogger(__name__)

TOOLS = [
    {"type": "function", "name": "find_room", "description": "강의실/호수 이름으로 위치 찾기. 예: 'B112 어디야'",
     "parameters": {"type": "object", "properties": {"room": {"type": "string"}}, "required": ["room"]}},
    {"type": "function", "name": "find_professor_office", "description": "교수 이름으로 연구실 찾기",
     "parameters": {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}},
    {"type": "function", "name": "find_class",
     "description": "강의명으로 강의실 찾기. 같은 강의를 여러 교수·분반이 개설할 수 "
                    "있으므로 교수명·분반·시간이 언급되면 함께 포함",
     "parameters": {"type": "object",
                    "properties": {
                        "course": {"type": "string"},
                        "professor": {"type": "string", "description": "언급된 담당 교수 이름"},
                        "section": {"type": "string", "description": "분반 (예: '2분반', '002')"},
                        "time": {"type": "string", "description": "언급된 요일/시간"},
                    },
                    "required": ["course"]}},
    {"type": "function", "name": "find_nearest_facility",
     "description": "가까운 편의시설 찾기. type: 화장실|음수대|편의점|카페",
     "parameters": {"type": "object", "properties": {"type": {"type": "string"}}, "required": ["type"]}},
    {"type": "function", "name": "find_empty_room",
     "description": "지금 시간에 비어있는(수업 없는) 강의실 찾기",
     "parameters": {"type": "object", "properties": {}, "required": []}},
]

DISPATCH = {
    "find_room": resolvers.find_room,
    "find_professor_office": resolvers.find_professor_office,
    "find_class": resolvers.find_class,
    "find_nearest_facility": resolvers.find_nearest_facility,
    "find_empty_room": resolvers.find_empty_room,
}


def handle(store, text, current_node=None):
    if not os.environ.get("GEMINI_API_KEY"):
        return None
    try:
        from google import genai
        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        interaction = client.interactions.create(
            model=os.environ.get("NLU_MODEL", "gemini-3.1-flash-lite"),
            input=text,
            tools=TOOLS,
            generation_config={"tool_choice": "any"},
        )
        step = next(s for s in interaction.steps if s.type == "function_call")
        return DISPATCH[step.name](store, **step.arguments, current_node=current_node)
    except Exception:
        logger.exception("Gemini NLU 호출 실패 — 룰 폴백으로 전환")
        return None  # 어떤 실패든 룰 매칭으로 (오프라인 데모 생명줄, §7.2)
