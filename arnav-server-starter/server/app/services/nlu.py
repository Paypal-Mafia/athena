"""LLM function calling NLU (W3, D 담당 구현). 실패·키 없음 -> None 반환 -> 라우터가 룰 폴백으로 전환.
질의당 LLM 호출 1회, 응답 문장은 resolvers의 템플릿 사용 (재호출 금지, §7.1)."""
import os

from . import resolvers

TOOLS = [
    {"name": "find_room", "description": "강의실/호수 이름으로 위치 찾기. 예: 'B112 어디야'",
     "input_schema": {"type": "object", "properties": {"room": {"type": "string"}}, "required": ["room"]}},
    {"name": "find_professor_office", "description": "교수 이름으로 연구실 찾기",
     "input_schema": {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}},
    {"name": "find_class", "description": "강의명으로 강의실 찾기. 시간 언급 시 time 포함",
     "input_schema": {"type": "object", "properties": {"course": {"type": "string"}, "time": {"type": "string"}},
                      "required": ["course"]}},
    {"name": "find_nearest_facility", "description": "가까운 편의시설 찾기. type: 화장실|음수대|편의점|카페",
     "input_schema": {"type": "object", "properties": {"type": {"type": "string"}}, "required": ["type"]}},
]

DISPATCH = {
    "find_room": resolvers.find_room,
    "find_professor_office": resolvers.find_professor_office,
    "find_class": resolvers.find_class,
    "find_nearest_facility": resolvers.find_nearest_facility,
}


def handle(store, text, current_node=None):
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    try:
        import anthropic
        client = anthropic.Anthropic()
        msg = client.messages.create(
            model=os.environ.get("NLU_MODEL", "claude-haiku-4-5"),
            max_tokens=200,
            tools=TOOLS,
            tool_choice={"type": "any"},
            messages=[{"role": "user", "content": text}],
        )
        call = next(b for b in msg.content if b.type == "tool_use")
        return DISPATCH[call.name](store, **call.input, current_node=current_node)
    except Exception:
        return None  # 어떤 실패든 폴백으로
