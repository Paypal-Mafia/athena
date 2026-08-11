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

from qna.services.material import locate_evidence
from qna.services.retrieval import search_pages

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-3.1-flash-lite"

# 이 답이 어디서 왔는가. 화면이 근거를 다르게 그리고, 학생이 시험 범위를 판단할 때
# 쓴다. models.py의 Answer.Source와 같은 문자열이어야 한다(테스트가 지킨다).
SOURCE_MATERIAL = "material"
SOURCE_WEB = "web"

# 프롬프트에 싣는 이전 문답의 최대 개수. 자료만으로 이미 2,400 토큰이라
# 이력이 쌓이는 만큼 응답이 느려지고 비용이 는다.
MAX_HISTORY_TURNS = 6

# 다른 주차에서 실어 오는 페이지 수. 이 칸은 이미 실패한 뒤의 재시도라 지연이
# 사용자 대기 시간에 그대로 더해진다 — 넓게 긁을수록 느려진다. 3에서 시작해
# 실측으로 조정한다.
CROSS_WEEK_PAGES = 3

# 답변·근거를 한 번에 받는다. 근거가 없으면 page 0 / quote 빈 문자열로 온다.
RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "answer": {
            "type": "STRING",
            "description": "학생 화면에 보이는 답변 본문. 사실형 질문은 2~3문장, "
                           "설명형 질문은 단계로 나눠 쓴다. evidence_quote와 달리 "
                           "길이 제한이 없고 자기 말로 풀어 쓴다.",
        },
        "evidence_page": {"type": "INTEGER", "description": "근거가 있는 페이지 번호. 없으면 0"},
        "evidence_quote": {
            "type": "STRING",
            "description": "자료에서 연속으로 이어진 한 구간을 그대로 복사한 60자 이내 문장",
        },
        # **required에 반드시 넣는다.** optional로 두면 이 스키마를 쓰는 strict
        # 모드 제공자(mercury.py·openai_chat.py)가 요청 자체를 400으로 거부한다 —
        # 둘 다 json_schema에 "strict": True를 보내고, to_json_schema가 required를
        # 그대로 복사하며 additionalProperties: false를 붙이는데, strict 모드는
        # properties의 모든 키가 required에 있을 것을 요구한다. 크로스위크만이
        # 아니라 QNA_FAST_MODEL 캐스케이드 전체가 이 경로로 죽는다.
        # 평소 경로(이번 주차 자료)에서 모델이 채울 값이 없다는 문제는 evidence_page가
        # 이미 같은 방식으로 푼다 — 필수로 두고 "없으면 0" 관례를 description에
        # 적는다. _ask_once가 `or None`으로 0을 None으로 접고 _accept_cross가
        # falsy week를 거절하므로, 0이 와도 평소 경로가 그대로 돈다.
        "evidence_week": {
            "type": "INTEGER",
            "description": "근거가 있는 주차 번호. 이번 주차 자료에서 찾았으면 0",
        },
    },
    "required": ["answer", "evidence_page", "evidence_quote", "evidence_week"],
}

# 인용 규칙만 있던 동안 모델은 답변까지 인용문처럼 한 줄로 썼다. 지시문 전체에서
# "짧게·그대로·한 문장"이 다섯 번 나오고 "설명하라"는 한 번도 안 나왔기 때문이다.
# 규칙이 부족했던 것이 아니라 **두 값에 대한 규칙이 분리되지 않은 것**이 문제다.
#
# 마지막 줄이 안전장치다. "길게 쓰라"는 지시는 없는 내용을 지어내는 경로를 여는데,
# 그것을 여기서 막는다. 이 줄이 안 먹으면 grounding_rate가 떨어지고, 그게 이
# 변경의 실패 신호다.
_ANSWER_RULES = (
    "answer 규칙 (학생 화면에 본문으로 보이는 값):\n"
    "- 사실 하나를 묻는 질문(무엇/몇/얼마/어느)은 결론 한 문장과 그 이유 한두 "
    "문장으로 끝낸다. 늘리지 않는다.\n"
    "- 설명을 요구하는 질문(설명해/왜/어떻게/차이/비교/과정)은 단계나 항목으로 "
    "나눠 쓴다. 각 단계가 무엇을 하고 왜 그렇게 하는지 적는다.\n"
    "- 자료의 문장을 그대로 옮겨 적지 않는다. 처음 듣는 학생에게 말하듯 풀어 쓴다.\n"
    "- 자료 여러 쪽에서 가져왔으면 해당 문장 끝에 (8쪽)처럼 쪽수를 적는다.\n"
    "- 자료에 없는 내용으로 분량을 채우지 않는다. 자료에 있는 만큼만 쓴다.\n"
)

# 이 규칙이 없으면 모델이 자료의 떨어진 두 곳을 이어붙여 인용한다. 그러면 그
# 인용문이 자료 어디에도 없어서 하이라이트가 실패한다 — 실측에서 성립률이
# 3건 중 1건까지 떨어졌고, 이 문구를 넣은 뒤 6건 중 6건이 됐다.
_QUOTE_RULES = (
    "evidence_quote 규칙 (answer와 다른 값이다 — 화면 하이라이트용이라 짧고 원문 "
    "그대로여야 한다. 아래는 answer에 적용되지 않는다):\n"
    "- 반드시 === 강의자료 === 블록의 텍스트에서 그대로 복사한다. 다른 데서 읽은 "
    "글자를 옮겨 적지 않는다.\n"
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


# ── 프롬프트 계층 ────────────────────────────────────────────
#
# Gemini는 prefix 캐시라, 앞쪽이 조금만 바뀌면 그 아래 전체가 무효가 된다.
# 그래서 **변경 주기가 느린 것부터** 쌓는다. 실측(30문항)에서 6주차 자료는
# 프롬프트의 65%가 캐시로 덮였고, 5주차는 최소 토큰 문턱 아래라 0%였다.
#
#   global   전역     인용 규칙·출력 형식. 서비스가 사는 동안 거의 안 변한다
#   class    수업     과목·교수·학과
#   week     주차     주차 번호 + 강의자료 전문 (가장 크다)
#   ───────────────── 여기까지가 캐시 대상 ─────────────────
#   history  턴       이전 대화 (6턴 상한 때문에 매 턴 통째로 바뀐다)
#   question 매 요청  지금 질문
#
# 계층을 지키는 일은 사람의 규율이 아니라 테스트가 한다(test_prompt_layers.py).
# 앞으로 할루시네이션을 잡으려고 문구를 더할 때, 어느 계층에 넣을지 정하지
# 않으면 테스트가 막는다 — 캐시는 조용히 깨지고, 깨진 걸 나중에 알면 비싸다.

_GLOBAL_LAYER = (
    "대학 수업의 강의자료에 근거해 학생의 질문에 답하세요. "
    "확실하지 않으면 모른다고 답하고 추측하지 마세요.\n\n"
    + _ANSWER_RULES + "\n"
    + _QUOTE_RULES + "\n"
)


def _class_layer(class_offering):
    return (f"수업: '{class_offering.name}' ({class_offering.professor} 교수, "
            f"{class_offering.dept} 개설)\n\n")


def _week_layer(week, pages):
    head = f"진도: {week}주차\n\n"
    if not pages:
        return head
    material = "\n\n".join(f"[p.{number}]\n{text}"
                           for number, text in sorted(pages.items()) if text)
    return (head
            + "아래는 이 주차의 강의자료 전문입니다. 반드시 이 자료에 근거해 답하고, "
              "자료에 없는 내용은 모른다고 답하세요.\n\n"
            + f"=== 강의자료 ===\n{material}\n=== 끝 ===\n\n")


def _anchor_layer(anchor):
    """학생이 슬라이드에서 가리킨 자리. 없으면 빈 문자열.

    **캐시 접두사에 넣지 않는다.** week 층에 넣으면 질문마다 접두사가 달라져
    프롬프트 캐시가 통째로 죽는다. 질문 층 앞에 따로 두면 비용 증가가 앵커
    텍스트 400자뿐이다.

    지시대명사를 어디에 연결할지 명시하는 문장이 핵심이다. 텍스트만 던지면
    모델은 그것이 인용인지 질문의 일부인지 모른다.
    """
    text = (anchor or {}).get("text") if isinstance(anchor, dict) else None
    text = (text or "").strip()
    if not text:
        return ""
    page = (anchor or {}).get("page")
    where = f"{page}쪽" if page else "자료"
    return ("학생이 강의자료의 다음 부분을 가리키며 물었습니다. 질문의 '이거', "
            "'여기', '이 부분'은 모두 아래를 뜻합니다.\n\n"
            f"=== 가리킨 곳 ({where}) ===\n{text}\n=== 끝 ===\n\n")


def _anchor_text(anchor):
    """검색어에 보탤 앵커 텍스트. 가리킨 자리가 곧 무엇을 찾는지의 단서다."""
    if not isinstance(anchor, dict):
        return ""
    return (anchor.get("text") or "").strip()


def _cross_week_layer(hits):
    """다른 주차에서 찾아온 페이지들. week 층과 달리 **캐시 대상이 아니다.**

    이 층은 이번 주차에서 실패했을 때만 만들어진다. 평소 경로에 끌어들이면
    프롬프트 캐시 접두사가 질문마다 달라져 이 설계의 전제가 무너진다.
    """
    if not hits:
        return ""
    body = "\n\n".join(f"[{hit['week']}주차 p.{hit['page']}]\n{hit['text']}"
                       for hit in hits)
    return ("이번 주차 자료에서는 근거를 찾지 못했습니다. 아래는 같은 수업의 다른 "
            "주차 자료에서 찾은 부분입니다. 여기에 근거가 있으면 그것으로 답하고 "
            "evidence_week에 그 주차 번호를, evidence_page에 그 쪽수를 적으세요. "
            "여기에도 없으면 모른다고 답하세요.\n\n"
            f"=== 다른 주차 자료 ===\n{body}\n=== 끝 ===\n\n")


def prompt_layers(class_offering, question_text, week, pages=None, history=None,
                  anchor=None, cross=None):
    """[(계층 이름, 텍스트)] — 변경 주기가 느린 것부터.

    cross는 크로스위크 재질문에서만 채워지는 층이다(retrieval.search_pages의
    hits). 문자열을 나중에 잘라 끼우면(rpartition 등) 질문 텍스트에 우연히
    같은 구분자가 있을 때 잘못된 자리에 끼어든다 — 그래서 진짜 계층으로
    prompt_layers 순서에 넣는다. anchor 바로 뒤, history 앞이다: week 층처럼
    "이번 요청에서만 유효한 참고 자료"라는 성격이 anchor와 같고, history/question
    보다는 앞에 있어야 모델이 지금 질문을 향한 근거로 읽는다.
    """
    return [
        ("global", _GLOBAL_LAYER),
        ("class", _class_layer(class_offering)),
        ("week", _week_layer(week, pages)),
        ("anchor", _anchor_layer(anchor)),
        ("cross", _cross_week_layer(cross or [])),
        ("history", _history_block(history)),
        ("question", f"질문: {question_text}"),
    ]


CACHEABLE_LAYERS = ("global", "class", "week")


def cacheable_prefix(class_offering, week, pages=None):
    """캐시로 덮을 수 있는 앞부분. 질문이 무엇이든 글자까지 같아야 한다."""
    return "".join(text for name, text in
                   prompt_layers(class_offering, "", week, pages)
                   if name in CACHEABLE_LAYERS)


def build_prompt(class_offering, question_text, week, pages=None, history=None,
                 anchor=None, cross=None):
    return "".join(text for _, text in
                   prompt_layers(class_offering, question_text, week, pages, history,
                                 anchor, cross))


def build_contents(class_offering, question_text, week, pages=None, history=None, pdf=None):
    """[(종류, 내용)] — 종류는 "text" 또는 "pdf". SDK 타입은 호출부에서 만든다.

    PDF 원본을 함께 실으면 텍스트 추출이 잃어버린 것을 모델이 볼 수 있다:
    의사코드의 ← ≥ 같은 기호, 표의 행·열 구조. 실측에서 원문 ⌊i/2⌋가 'i/2'로
    뭉개져 모델이 틀린 답을 낸 자리가 정확히 이것이다.

    **텍스트를 빼지 않는다.** 근거 하이라이트가 추출된 텍스트 좌표 위에서
    동작하기 때문이다. 이해는 이미지로, 인용은 텍스트로 나눈다 — 인용 규칙에
    "=== 강의자료 === 블록에서 그대로 복사한다"를 못 박아 둔 이유다.

    **PDF는 주차 계층 자리에 들어간다.** 주차 단위로 고정이라 캐시 대상이고,
    이력·질문 뒤로 밀리면 캐시에서 빠진다.
    """
    layers = prompt_layers(class_offering, question_text, week, pages, history)
    if not pdf:
        return [("text", "".join(text for _, text in layers))]

    cut = [name for name, _ in layers].index("week") + 1
    return [
        ("text", "".join(text for _, text in layers[:cut])),
        ("pdf", pdf),
        ("text", "".join(text for _, text in layers[cut:])),
    ]


# ── 2단계: 인터넷 검색 ──────────────────────────────────────
#
# 강의자료에 근거가 없을 때만 여기로 온다. **1단계는 조금도 바뀌지 않는다** —
# 근거 성립률과 거절 정확도가 그 경로 위에서 재어지는 우리 유일한 자동
# 잣대이기 때문이다. 한 호출에 검색을 섞으면 모델이 웹 문장을 evidence_quote에
# 옮겨 적어 성립률이 무너지고, 그때 우리는 원인이 웹인지 추출인지 구분할 수
# 없게 된다.
#
# 이 단계 프롬프트에는 **자료 전문을 싣지 않는다.** 정의상 자료에 없는
# 질문이라 5,000 토큰을 다시 실어도 답이 나아지지 않고, 실으면 모델이 그 안에서
# 인용문을 고르려 든다 — 없는 근거를 만들어내는 바로 그 경로다. 인용 규칙도
# 빼는데, 칠할 자료가 없는 단계에서 "그대로 복사하라"는 지시는 해로울 뿐이다.

# 이 문구는 검색이 돌았을 때와 안 돌았을 때 **둘 다 맞아야 한다.** 무료 티어에서
# 검색 도구가 막히면(429) 도구 없이 다시 부르는데, "인터넷에서 찾은 내용입니다"라고
# 지시해 두면 검색하지 않은 답이 검색한 답으로 위장된다.
_WEB_LAYER = (
    "학생이 물은 것이 이 주차 강의자료에서 확인되지 않았습니다. 강의자료 밖의 "
    "지식으로 답하세요.\n"
    "- 강의자료에서 확인된 내용이 아니라는 점을 한 문장으로 먼저 밝힙니다.\n"
    "- 확실하지 않으면 모른다고 답하고 추측하지 않습니다.\n"
    "- 시험 범위는 교수님 자료가 기준이라는 점을 덧붙이지 않습니다 — 화면이 이미 "
    "표시합니다.\n"
    "- 이 수업 수준에 맞게, 군더더기 없이 설명합니다.\n\n"
)


def build_web_prompt(class_offering, question_text, week, pages=None, history=None):
    """검색 단계 프롬프트. pages는 받지만 **싣지 않는다** — 호출부를 1단계와
    같은 모양으로 두려고 받는다. 자료를 싣지 않는 것이 이 함수의 요점이다.
    """
    return (_WEB_LAYER
            + _class_layer(class_offering)
            + f"진도: {week}주차\n\n"
            + _history_block(history)
            + f"질문: {question_text}")


def web_model():
    """검색에 쓸 모델. Mercury가 기본이어도 검색은 Gemini가 한다."""
    from qna.services import mercury

    chosen = os.environ.get("QNA_WEB_MODEL")
    if chosen:
        return chosen
    careful = os.environ.get("QNA_MODEL", DEFAULT_MODEL)
    return DEFAULT_MODEL if mercury.handles(careful) else careful


def _call_web(prompt, model):
    """(답변 텍스트, 출처 목록). 테스트는 이 함수를 monkeypatch로 갈아끼운다."""
    from qna.services import websearch

    text, sources, _usage = websearch.ask(prompt, model)
    return text, sources


def _web_answer(class_offering, question_text, week, history=None):
    """{"content", "sources"} 또는 None.

    실패하면 None을 돌려주고 호출부가 1단계 답을 그대로 쓴다 — 폴백의 폴백이다.
    검색이 죽었다고 답을 버리면 근거 없는 답보다 못한 무답이 된다.
    """
    from qna.services import websearch

    try:
        websearch.check_credentials()
    except RuntimeError as exc:
        logger.info("%s — 인터넷 검색을 쓰지 않는다.", exc)
        return None

    prompt = build_web_prompt(class_offering, question_text, week, history=history)
    try:
        text, sources = _call_web(prompt, web_model())
    except Exception:
        logger.exception("인터넷 검색 실패 — 자료 기반 답을 그대로 쓴다.")
        return None

    content = (text or "").strip()
    if not content:
        return None
    return {"content": content, "sources": sources or []}


def extract_usage(response):
    """{prompt_tokens, cached_tokens, output_tokens}.

    평가(계획 A)의 토큰 지표와 캐시 관측(계획 B)의 hit ratio가 둘 다 여기서
    나온다. SDK가 필드를 안 채워 보내는 경우가 있어 없으면 0으로 둔다 —
    관측이 본 기능을 터뜨리면 안 된다. 캐시를 안 쓰는 지금은 cached_tokens가
    0이고, 그 0이 곧 계획 B의 before 값이다.
    """
    meta = getattr(response, "usage_metadata", None)
    return {
        "prompt_tokens": getattr(meta, "prompt_token_count", 0) or 0,
        "cached_tokens": getattr(meta, "cached_content_token_count", 0) or 0,
        "output_tokens": getattr(meta, "candidates_token_count", 0) or 0,
    }


def call_contents_raw(contents, model=None, timeout_ms=60_000, cache_key=None,
                      schema=None):
    """(응답 텍스트, usage). 이 함수가 LLM과 닿는 유일한 지점이다.

    cache_key는 캐시 관측(cache_probe)이 쓴다. 같은 앞부분을 쓰는 요청을 같은
    캐시로 몰아주는 값인데 **OpenAI에만 있다** — Gemini는 프리픽스 해시로 알아서
    묶고, Mercury는 캐시 자체가 관측되지 않았다. 지원하지 않는 쪽에서는 조용히
    무시한다: 답변 경로는 이 인자를 쓰지 않으므로 동작이 조금도 바뀌지 않는다.

    contents는 [(종류, 내용)] — build_contents가 만든 모양. PDF가 섞여 있으면
    파트로 나눠 보낸다. 자료 원본까지 실으면 요청이 커져서 기본 제한시간을
    답변 경로(30초)보다 넉넉히 잡는다.

    모델 이름만 보고 업체를 고른다. 여기가 유일한 갈림길이라, 다른 생성 방식을
    재볼 때(계획 D — diffusion LM) 나머지 코드는 건드리지 않는다.

    schema를 주면 그 모양으로 받는다. 기본은 RESPONSE_SCHEMA — 답변 경로는 이
    인자를 쓰지 않으므로 동작이 조금도 바뀌지 않는다. 평가의 LLM 심판이 이걸
    쓴다(evaluation.JUDGE_SCHEMA). 어댑터 둘은 이미 schema를 받고 없으면 스스로
    RESPONSE_SCHEMA로 되돌리므로, 여기서는 그대로 넘긴다.
    """
    from google import genai
    from google.genai import types

    from qna.services import mercury, openai_chat

    model = model or os.environ.get("QNA_MODEL", DEFAULT_MODEL)
    if mercury.handles(model):
        return mercury.call_contents(contents, model, timeout_ms=timeout_ms,
                                     schema=schema)
    if openai_chat.handles(model):
        return openai_chat.call_contents(contents, model, timeout_ms=timeout_ms,
                                         cache_key=cache_key, schema=schema)

    parts = []
    for kind, payload in contents:
        if kind == "pdf":
            parts.append(types.Part.from_bytes(data=payload, mime_type="application/pdf"))
        else:
            parts.append(types.Part(text=payload))

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"],
                          http_options={"timeout": timeout_ms})
    response = client.models.generate_content(
        model=model,
        contents=parts,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=RESPONSE_SCHEMA if schema is None else schema,
        ),
    )
    return response.text or "", extract_usage(response)


def call_model_raw(prompt, model=None, schema=None):
    """텍스트 하나만 보내는 경우. 상류가 멈춰도 워커를 30초 이상 붙잡지 않는다."""
    return call_contents_raw([("text", prompt)], model=model, timeout_ms=30_000,
                             schema=schema)


def check_credentials(model=None):
    """이 모델을 부를 자격이 있는가. 없으면 RuntimeError.

    30문항을 다 태우고 나서 "키가 없습니다"를 30번 보는 건 낭비다. 어느 업체
    키가 필요한지는 모델 이름이 정하므로, 부르는 쪽은 여기만 물으면 된다.
    """
    from qna.services import mercury, openai_chat

    model = model or os.environ.get("QNA_MODEL", DEFAULT_MODEL)
    if mercury.handles(model):
        mercury.check_credentials()
    elif openai_chat.handles(model):
        openai_chat.check_credentials()
    elif not os.environ.get("GEMINI_API_KEY"):
        raise RuntimeError("GEMINI_API_KEY가 없습니다.")


def _call_model(prompt, model=None):
    """실제 LLM 호출. 테스트는 이 함수를 monkeypatch로 갈아끼운다.

    캐스케이드가 모델을 갈아끼우며 부르므로 model을 받는다 — 기본값을 두어
    한 모델만 쓰는 호출부는 그대로다.
    """
    text, _usage = call_model_raw(prompt, model=model)
    return text


# ── 모델 캐스케이드 ──────────────────────────────────────────
#
# 빠른 모델을 먼저 쓰고, 근거가 성립하지 않을 때만 정확한 모델로 되묻는다.
#
# **왜 되는가.** 우리는 인용문이 원문에서 되찾아지는지 런타임에 공짜로 검증할
# 수 있다 — LLM 심판이 아니라 문자열 매칭이라 결정적이고 비용이 0이다. 화면에
# 근거를 칠하려고 만든 locate_evidence가 그대로 심판이 된다.
#
# **측정치가 이 설계를 가리켰다** (각 3회 평균):
#
#                     Mercury 2   Gemini flash-lite
#     근거 페이지 정확도    100%        100%
#     답변 정확도          92.6%       94.4%
#     인용문 성립률        82.7%       98.7%   ← 여기서만 진다
#     지연 p50           1,047ms     2,184ms
#
# Mercury가 못하는 건 "글자 그대로 옮기기" 하나뿐이고, 그게 우리가 검증할 수
# 있는 유일한 것이다. 되묻는 비율은 3회 실측 20.0 / 16.7 / 10.0%(평균 15.6%)이고
# 지연 p50은 1,303 / 1,070 / 1,139ms다. 같은 3회에서 근거 성립률은 100/100/100으로
# 편차가 0인데 답변 정확도는 100/94.4/88.9로 흔들린다 - 검증기가 지키는 축만
# 안 흔들린다는 뜻이고, 그게 이 구조의 값어치다.
# 상세: docs/qna/2026-08-11-cascade-repeat-results.md


def fast_model_users():
    """빠른 모델을 받을 학번 집합. 비어 있으면 "전원"을 뜻한다.

    학번은 username이다(accounts.User 참조). 쉼표로 적고 공백은 흘린다.
    """
    raw = os.environ.get("QNA_FAST_MODEL_USERS", "")
    return {part.strip() for part in raw.split(",") if part.strip()}


def _fast_allowed(username):
    """이 사람에게 빠른 모델을 써도 되는가.

    **목록이 비어 있으면 전원 허용이다.** 반대로 두면(목록이 비면 아무도 허용
    안 함) 목록을 안 채운 상태에서 캐스케이드가 조용히 꺼지고, 켠 줄 알았는데
    안 빨라지는 이유를 한참 찾게 된다. 기존 동작 보존이 기본값이어야 한다.

    목록이 있는데 username이 없으면(익명·배치 작업) 허용하지 않는다 — 명시적으로
    누구인지 아는 사람에게만 주는 것이 이 기능의 요점이다.
    """
    allowed = fast_model_users()
    if not allowed:
        return True
    return bool(username) and username in allowed


def cascade_models(username=None):
    """시도할 모델 순서. 환경변수가 정한다 — 코드를 고치지 않고 실험한다.

    QNA_FAST_MODEL을 비워두면 지금까지처럼 기본 모델 하나만 쓴다.

    QNA_FAST_MODEL_USERS에 학번을 적어두면 **그 사람들만** 빠른 모델을 탄다.
    데모에서 발표자만 실험 경로를 쓰고 학생·심사위원은 검증된 경로에 두려는
    것이다. 허용되지 않으면 빠른 모델이 애초에 없는 것처럼 굴어야 한다 — 목록만
    걸러내고 나머지는 그대로 두면 check_credentials까지 자동으로 따라온다.
    허용되지 않은 사람에게 INCEPTION_API_KEY를 요구하지 않는 것이 그 효과다.
    """
    careful = os.environ.get("QNA_MODEL", DEFAULT_MODEL)
    fast = os.environ.get("QNA_FAST_MODEL")
    if not _fast_allowed(username):
        fast = None
    return [fast, careful] if fast and fast != careful else [careful]


def _accept(draft, verify_pages):
    """이 답을 그대로 내보내도 되는가.

    근거를 주장하지 않았으면 되묻지 않는다 — "자료에 없습니다"는 실패가 아니라
    옳은 거절이고, 실측에서 두 모델 모두 100%였다. 되물으면 비용만 든다.
    """
    if not verify_pages:
        return True                      # 검증할 원문이 없으면 심판이 없다
    page = draft.get("evidence_page") or 0
    quote = (draft.get("evidence_quote") or "").strip()
    if not page or not quote:
        return True
    return bool(locate_evidence(verify_pages.get(page, ""), quote))


def _accept_cross(draft, hits, materials):
    """다른 주차 답을 그대로 내보내도 되는가.

    이번 주차 판정(_accept)과 규칙이 다르다. 저기서는 "근거를 주장하지 않았으면
    통과"지만, 여기서는 **근거가 없으면 실패다** — 이 칸에 온 이유가 근거를 찾기
    위해서인데 근거 없는 답을 받으면 웹 검색으로 갈 기회를 날린다.

    검증은 page_map()으로 한다. hits가 들고 있는 text는 layout 판이라 프롬프트에
    싣기에는 맞지만(표가 표로 남는다) 근거를 되찾는 기준으로는 못 쓴다 — 다단
    슬라이드에서 왼쪽·오른쪽 단이 같은 줄에 섞여 문장이 끊기고, 실측에서 성립률이
    100%에서 68%로 떨어졌다(material.py의 EXTRACTORS 주석). pages와 verify_pages를
    나눠 쓰는 규율이 여기서도 그대로다.
    """
    if not draft:
        return False
    quote = (draft.get("evidence_quote") or "").strip()
    week, page = draft.get("evidence_week"), draft.get("evidence_page")
    if not quote or not week or not page:
        return False
    if not any(hit["week"] == week and hit["page"] == page for hit in hits):
        # 실어 보내지 않은 페이지를 가리켰다 — 지어낸 것이다.
        return False
    material = next((m for m in (materials or []) if m.week == week), None)
    if material is None:
        return False
    return bool(locate_evidence(material.page_map().get(page, ""), quote))


def cascade(models, attempt, verify_pages):
    """(채택한 답, 실제로 부른 모델 목록).

    통과하는 답이 없으면 마지막 답이라도 쓴다 — 되묻기가 다 실패했다고 답을
    버리면, 근거 없는 답보다 못한 무답이 된다.
    """
    last, used = None, []
    for model in models:
        used.append(model)
        draft = attempt(model)
        if draft is None:
            continue
        last = draft
        if _accept(draft, verify_pages):
            return draft, used
    return last, used


def _ask_once(class_offering, question_text, week, pages, history, model, anchor=None,
              cross_hits=None):
    """모델 한 번 호출해 초안을 만든다. 실패하면 None.

    cross_hits는 크로스위크 재질문에서만 채워진다(retrieval.search_pages의
    결과). prompt_layers가 진짜 계층(cross)으로 끼워 넣는다 — 예전에는
    rpartition("질문: ")으로 프롬프트 문자열을 잘라 끼웠는데, 질문 텍스트에
    우연히 "질문: "이 들어 있으면(예: "질문: 이거 뭐야") 마지막 출현이 질문
    안쪽이라 블록이 질문 한복판에 박혔다. 문자열 수술 대신 build_prompt에
    넘긴다.
    """
    prompt = build_prompt(class_offering, question_text, week, pages, history, anchor,
                          cross_hits)
    try:
        raw = _call_model(prompt, model)
    except Exception:
        logger.exception("답변 생성 실패 (%s) — 질문만 저장한다.", model)
        return None

    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        # 구조화 출력이 깨졌다. 반쪽 답변을 저장하느니 답변을 만들지 않는다.
        logger.warning("모델 응답이 JSON이 아니다 (%s) — 답변을 만들지 않는다.", model)
        return None
    if not isinstance(data, dict):
        return None

    content = str(data.get("answer") or "").strip()
    if not content:
        return None
    return {"content": content,
            "evidence_page": data.get("evidence_page") or 0,
            "evidence_quote": str(data.get("evidence_quote") or "").strip(),
            "evidence_week": data.get("evidence_week") or None}


def generate_answer(class_offering, question_text, week, pages=None, history=None,
                    verify_pages=None, allow_web=True, anchor=None,
                    cross_materials=None, asker=None):
    """{"content", "evidence_week", "evidence_page", "evidence_quote", "source",
    "web_sources"} 또는 None.

    pages는 프롬프트에 실을 텍스트(열 배치 판), verify_pages는 근거를 되찾을
    기준 텍스트다. 둘이 다른 이유는 material.py 참조.

    anchor는 학생이 슬라이드에서 가리킨 자리(Question.anchor)다. week 층이
    아니라 별도 층으로 실어 캐시 접두사를 건드리지 않는다 — _anchor_layer 참조.

    QNA_FAST_MODEL이 지정돼 있으면 그 모델로 먼저 묻고, 인용문이 원문에서
    되찾아지지 않을 때만 기본 모델로 되묻는다. 지정하지 않으면 지금까지처럼
    한 번만 부른다.

    asker는 질문한 사람의 학번(username)이다. QNA_FAST_MODEL_USERS로 캐스케이드를
    일부 계정에만 열어둘 때 쓴다 — **모델 객체가 아니라 문자열을 받는다.** 이
    모듈이 Django 모델을 알게 되면 평가 커맨드·테스트가 DB 없이 못 돈다.

    자료에서 근거를 못 찾으면 **먼저 다른 주차를 뒤지고**(cross_materials), 그
    다음에 인터넷 검색으로 넘어간다. 순서가 바뀌면 자료에 있는 답을 웹에서
    가져오게 되는데, 시험은 교수 자료에서 나온다.

    자료에서 근거를 못 찾았으면 인터넷 검색으로 다시 묻는다(2단계). allow_web을
    끄면 그 단계를 건너뛴다 — **품질 평가는 반드시 꺼야 한다.** 함정 문항이
    재는 것이 "자료에 없으면 거절하는가"인데, 켜면 거절하지 않는 게 정답이
    되어 잣대가 무의미해진다.

    LLM 호출 실패는 예외를 밖으로 던지지 않는다. 프롬프트 구성 단계의 오류는
    호출부 버그이므로 그대로 전파된다 — LLM 장애로 위장되면 디버깅이 안 된다.
    """
    models = cascade_models(asker)
    try:
        for model in models:
            check_credentials(model)
    except RuntimeError as exc:
        logger.info("%s — 답변을 생성하지 않는다.", exc)
        return None

    draft, used = cascade(
        models,
        lambda model: _ask_once(class_offering, question_text, week, pages,
                                history, model, anchor),
        verify_pages if verify_pages is not None else pages,
    )
    if len(used) > 1:
        logger.info("근거가 성립하지 않아 되물었다: %s", " → ".join(used))
    if not draft:
        return None

    page, quote = draft["evidence_page"], draft["evidence_quote"]
    # 자료에 없는 페이지를 가리키면 근거로 인정하지 않는다. 페이지 없는 인용문도
    # 화면에서 칠할 곳이 없으므로 함께 버린다.
    if not pages or page not in pages:
        page, quote = None, ""

    evidence_week = None

    # 이번 주차에서 실패했다. 다른 주차를 뒤진다 — **여기서만** 돈다.
    if not page and cross_materials:
        hits = search_pages(cross_materials, f"{question_text}\n{_anchor_text(anchor)}",
                            k=CROSS_WEEK_PAGES, exclude_week=week)
        if hits:
            # careful 모델로 고정한다. models[-1]이 그것이다 — cascade_models()를
            # 다시 부르면 같은 요청 안에서 두 번 환경변수를 읽게 되고, asker를
            # 넘기는 것을 잊기 쉬운 자리가 하나 더 생긴다.
            cross = _ask_once(class_offering, question_text, week, pages, history,
                              models[-1], anchor, hits)
            accepted = _accept_cross(cross, hits, cross_materials)
            if accepted:
                logger.info("다른 주차에서 근거를 찾았다: %s주차 p.%s",
                            cross["evidence_week"], cross["evidence_page"])
                return {"content": cross["content"],
                        "evidence_week": cross["evidence_week"],
                        "evidence_page": cross["evidence_page"],
                        "evidence_quote": cross["evidence_quote"],
                        "source": SOURCE_MATERIAL, "web_sources": []}

    # 자료에서 근거를 못 찾았다 — 여기가 지금까지 "모르겠습니다"로 끝났던 자리다.
    from qna.services import websearch

    if not page and allow_web and websearch.enabled():
        web = _web_answer(class_offering, question_text, week, history)
        if web:
            # 자료에서 온 답이 아니므로 자료 근거는 붙이지 않는다. 붙이면 화면이
            # 웹에서 온 문장을 자료 몇 쪽이라고 가리킨다 — 거짓말이 된다.
            return {"content": web["content"], "evidence_week": None,
                    "evidence_page": None,
                    "evidence_quote": "", "source": SOURCE_WEB,
                    "web_sources": web["sources"]}

    return {"content": draft["content"], "evidence_week": evidence_week,
            "evidence_page": page, "evidence_quote": quote,
            "source": SOURCE_MATERIAL, "web_sources": []}
