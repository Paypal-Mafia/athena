"""줄 고르기 인용을 실제로 모델에게 물어보는 경로 (계획 A의 잣대로 재기 위한 것).

[spans.py](spans.py)가 자료에 번호를 붙이고 고른 구간을 잘라내는 일을 하고,
여기서는 **그 방식으로 모델에게 묻고 받은 것을 해석**한다.

**왜 answer.py에 넣지 않았나.** 애초엔 그 파일을 다른 작업이 점유하고 있어
갈아끼울 자리가 없었다. 지금은 `call_contents_raw(schema=...)`가 생겨서 합칠
자리 자체는 있다 — 다만 합치는 일은 **이 PR의 범위가 아니라서** 아직 안 했다.
`call`이 받는 것은 문자열 프롬프트 하나뿐이라 `call_contents_raw`의 [(종류,
내용)] 모양으로 감싸는 작업과, 그 뒤에 이 파일의 `call`을 지우고 호출부
(evaluate.py의 `ask_lines`)를 옮기는 작업이 따로 필요하다. 그 전에는 이
경로가 평가에서만 쓰인다.

**지금 방식과 무엇이 다른지, 무엇을 걸고 재는지는 spans.py 첫머리에 적어뒀다.**
판정 기준도 그쪽이 원본이다 — 근거 페이지·답변 정확도가 떨어지면 성립률이
100%여도 채택하지 않는다.
"""
import json
import os

from qna.services import spans
from qna.services.answer import (DEFAULT_MODEL, _class_layer, _history_block,
                                 extract_usage)

# 모델이 골라야 하는 것 — 옮겨 적을 것이 없다.
#
# evidence_page를 **함께** 받는 이유: 고른 줄에서 페이지가 이미 나오므로 답을
# 얻는 데는 필요 없다. 그런데 둘을 나란히 받으면 어긋나는지 볼 수 있고, 어긋남은
# 모델이 자기가 고른 자리를 모르고 골랐다는 신호다. 공짜로 얻는 관측이다.
LINE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "answer": {"type": "STRING", "description": "학생에게 보여줄 답변"},
        "evidence_page": {"type": "INTEGER", "description": "근거가 있는 페이지 번호. 없으면 0"},
        "evidence_first_line": {
            "type": "INTEGER",
            "description": "근거가 시작되는 줄 번호. 자료에 근거가 없으면 0",
        },
        "evidence_last_line": {
            "type": "INTEGER",
            "description": "근거가 끝나는 줄 번호. 한 줄이면 시작과 같은 번호",
        },
    },
    "required": ["answer", "evidence_page", "evidence_first_line", "evidence_last_line"],
}

# 지금 경로의 _QUOTE_RULES에 대응하는 자리. 하는 말이 정반대다 —
# "그대로 복사하라"가 아니라 "복사하지 말고 번호를 대라".
_LINE_RULES = (
    "근거를 고르는 규칙 (엄격히 지킬 것):\n"
    "- 자료의 각 줄 앞에 <번호>가 붙어 있습니다. 근거가 되는 줄의 번호를 고르세요.\n"
    "- **자료의 글자를 옮겨 적지 마세요.** 번호만 고르면 우리가 원문에서 잘라냅니다.\n"
    "- 근거가 여러 줄에 걸치면 첫 줄과 끝 줄 번호를 주세요. 그 사이가 통째로 인용됩니다.\n"
    "- 첫 줄과 끝 줄은 **같은 페이지**여야 하고, 끝 줄이 첫 줄보다 앞일 수 없습니다.\n"
    "- 질문에 가장 직접적으로 답하는 곳을 고르고, 필요 이상으로 넓게 잡지 마세요.\n"
    "- 자료에 근거가 없으면 evidence_first_line을 0으로 두고, 답변에도 자료에서 "
    "확인되지 않는다고 밝히세요.\n"
)

_GLOBAL_LAYER = (
    "대학 수업의 강의자료에 근거해 학생의 질문에 답하세요. "
    "확실하지 않으면 모른다고 답하고 추측하지 마세요.\n\n"
    + _LINE_RULES + "\n"
)

# 고를 수 없는 번호를 골랐을 때 남기는 표시.
#
# **빈 인용문으로 두면 안 된다.** 빈 값은 채점기에서 '근거를 주장하지 않음'이
# 되고, 그러면 지어낸 번호가 정당한 거절로 위장된다 — 겁먹고 다 거절하는 모델이
# 성립률 100%를 받는 역설을 D-03에서 이미 막아뒀다. 이 문구는 자료 어디에도
# 없으므로 되찾기가 실패하고, 실패가 곧 옳은 채점이다.
UNRESOLVED = "<고른 줄 {first}-{last}을 자료에서 찾을 수 없음>"


def build_prompt(class_offering, question_text, week, pages, history=None):
    """줄 번호가 붙은 자료를 실은 프롬프트.

    계층 순서는 지금 경로와 같다(전역 → 수업 → 주차+자료 → 이력 → 질문).
    비교 실험이므로 **달라지는 것은 인용 방식 하나여야** 한다.
    """
    numbered, _index = spans.numbered(pages or {})
    return (_GLOBAL_LAYER
            + _class_layer(class_offering)
            + f"진도: {week}주차\n\n"
            + "아래는 이 주차의 강의자료 전문입니다. 각 줄 앞의 <번호>로 근거를 "
              "가리키세요.\n\n"
            + f"=== 강의자료 ===\n{numbered}\n=== 끝 ===\n\n"
            + _history_block(history)
            + f"질문: {question_text}")


def interpret(raw, pages):
    """모델 응답(JSON 문자열) → 채점기가 먹는 outcome.

    {answer, evidence_page, evidence_quote, page_mismatch}

    인용문은 우리가 원문에서 잘라낸다. 그래서 성립이 **구조적으로** 보장되고,
    보장되지 않는 유일한 경우(고를 수 없는 번호)는 UNRESOLVED로 드러난다.
    """
    data = json.loads(raw)
    answer_text = str(data.get("answer") or "")
    stated_page = int(data.get("evidence_page") or 0)
    first = int(data.get("evidence_first_line") or 0)
    last = int(data.get("evidence_last_line") or 0) or first

    if not first:
        # 근거를 주장하지 않았다. 함정 문항에서 이것이 정답이다.
        return {"answer": answer_text, "evidence_page": 0, "evidence_quote": "",
                "page_mismatch": False}

    _numbered, index = spans.numbered(pages or {})
    found = spans.resolve(pages or {}, index, first, last)
    if not found:
        return {"answer": answer_text,
                # 주장한 사실은 남긴다. 말한 페이지가 없으면 자료에 없는 번호를 쓴다.
                "evidence_page": stated_page or -1,
                "evidence_quote": UNRESOLVED.format(first=first, last=last),
                "page_mismatch": False}

    return {"answer": answer_text,
            "evidence_page": found["page"],
            "evidence_quote": found["quote"],
            "evidence_span": list(found["span"]),
            "page_mismatch": bool(stated_page) and stated_page != found["page"]}


def call(prompt, model=None, timeout_ms=60_000):
    """(응답 텍스트, usage). answer.call_contents_raw의 줄 고르기 판이다.

    모델 이름으로 업체를 고르는 갈림길도 그쪽과 같은 모양으로 둔다 — diffusion
    모델에서 이 방식이 값을 하는지가 이 실험의 핵심 질문이라, 양쪽 다 되어야 한다.
    """
    from google import genai
    from google.genai import types

    from qna.services import mercury

    model = model or os.environ.get("QNA_MODEL", DEFAULT_MODEL)
    if mercury.handles(model):
        return mercury.call_contents([("text", prompt)], model,
                                     timeout_ms=timeout_ms, schema=LINE_SCHEMA)

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"],
                          http_options={"timeout": timeout_ms})
    response = client.models.generate_content(
        model=model,
        contents=[types.Part(text=prompt)],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=LINE_SCHEMA,
        ),
    )
    return response.text or "", extract_usage(response)
