"""강의자료 밖 질문에 답하는 단계 — 검색을 쓸 수 있으면 출처까지 붙인다.

**이 파일은 자료 근거 경로와 완전히 분리돼 있다.** answer.py의 1단계는 글자
하나 바뀌지 않는다. 근거 성립률·거절 정확도라는 우리 유일한 자동 잣대가 그
경로 위에서 재어지기 때문이다.

**구조화 출력을 쓰지 않는다.** Gemini는 검색 도구(google_search)와
response_schema를 함께 쓸 수 없다. 그런데 마침 여기서는 필요도 없다 — 칠할
자료가 없으니 evidence_page·evidence_quote가 무의미하다. 대신 답변 텍스트와
**출처 목록**을 받는다. 검색이 실제로 돌았다면 그 출처가 이 단계의 근거다.

**검색이 막히면 검색 없이라도 답한다.** 실측(2026-08-10): 같은 모델·같은
프롬프트로 도구 없이 부르면 200인데 google_search를 붙이면 429
RESOURCE_EXHAUSTED가 온다 — 무료 티어에서 검색 그라운딩 할당량이 0이다(계획
B의 명시적 캐시 limit=0과 같은 모양). 그때 1단계의 "자료에 없습니다"로
되돌아가면 사용자가 얻는 것이 없다. 검색은 출처를 **더** 얹는 일이고, 자료 밖
질문에 답하는 것이 본래 목적이다.

**출처를 지어내지 않는다.** 검색 없이 답했으면 출처는 빈 목록으로 나가고,
화면은 "인터넷 검색"이 아니라 "강의자료 밖"이라고 적는다. 검색하지 않은 답에
검색했다고 쓰는 것이 이 기능에서 할 수 있는 가장 나쁜 거짓말이다.

**Gemini만 쓴다.** Mercury(diffusion)에는 검색 도구가 없다.
"""
import logging
import os
import time

logger = logging.getLogger(__name__)

# 막힌 검색 호출은 실측 5.5초를 먹는다(SDK가 내부적으로 재시도한다). 검색 없는
# 같은 호출은 2.5초다. 매번 두드리면 자료 밖 질문마다 5.5초를 버리므로, 한 번
# 막히면 이 시간 동안은 건너뛴다. **영구히 포기하지는 않는다** — 분당 제한이었을
# 수도 있고, 그러면 될 것도 안 되게 된다.
GROUNDING_COOLDOWN_S = 600

_blocked_until = 0.0

# 출처를 30개 늘어놓으면 답변보다 목록이 길어진다. 사람이 확인할 만한 개수로 자른다.
MAX_SOURCES = 5

# 검색 왕복이 붙어 자료 경로(30초)보다 넉넉히 잡는다.
DEFAULT_TIMEOUT_MS = 45_000

# "검색 도구를 쓸 자격이 없다"는 신호. 제한시간 초과·서버 장애와 구별해야 한다 —
# 그것까지 뭉개서 재시도하면 원인을 영영 못 찾는다.
_GROUNDING_BLOCKED = ("RESOURCE_EXHAUSTED", "429", "not supported",
                      "INVALID_ARGUMENT", "PERMISSION_DENIED")


def enabled():
    """이 단계를 쓸 것인가. 기본은 켜짐 — 끄려면 QNA_WEB_SEARCH=0.

    켜려면 설정해야 하는 기능은 결국 안 켜진다. 반대로 테스트는 반드시 꺼야
    하므로(conftest가 끈다) 끄는 쪽을 명시적으로 만든다.
    """
    return os.environ.get("QNA_WEB_SEARCH", "1") != "0"


def check_credentials():
    if not os.environ.get("GEMINI_API_KEY"):
        raise RuntimeError("GEMINI_API_KEY가 없습니다.")


def extract_sources(response):
    """[{"title", "uri"}] — 모델이 실제로 참고한 웹 문서.

    SDK가 필드를 안 채워 보내는 경우가 있어 없으면 빈 목록으로 둔다. 출처가
    비었다고 답변을 버리지는 않는다 — 검색이 필요 없는 질문이었을 수 있고,
    애초에 검색이 안 돌았을 수도 있다.
    """
    found, seen = [], set()
    for candidate in getattr(response, "candidates", None) or []:
        meta = getattr(candidate, "grounding_metadata", None)
        for chunk in getattr(meta, "grounding_chunks", None) or []:
            web = getattr(chunk, "web", None)
            uri = getattr(web, "uri", "") if web else ""
            if not uri or uri in seen:
                continue
            seen.add(uri)
            found.append({"title": getattr(web, "title", "") or "", "uri": uri})
            if len(found) >= MAX_SOURCES:
                return found
    return found


def _grounding_blocked(exc):
    text = str(exc)
    return any(mark in text for mark in _GROUNDING_BLOCKED)


def _generate(prompt, model, timeout_ms, grounded):
    from google import genai
    from google.genai import types

    tools = [types.Tool(google_search=types.GoogleSearch())] if grounded else None
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"],
                          http_options={"timeout": timeout_ms})
    return client.models.generate_content(
        model=model,
        contents=[types.Part(text=prompt)],
        config=types.GenerateContentConfig(tools=tools),
    )


def clear_grounding_cooldown():
    """쿨다운을 지운다. 테스트가 서로에게 상태를 흘리지 않게 하는 용도."""
    global _blocked_until
    _blocked_until = 0.0


def ask(prompt, model, timeout_ms=DEFAULT_TIMEOUT_MS, call=None, clock=time.monotonic):
    """(답변 텍스트, 출처 목록, usage).

    call은 grounded 여부를 받아 응답을 돌려주는 함수 — 테스트가 갈아끼운다.
    """
    global _blocked_until
    from qna.services.answer import extract_usage

    call = call or (lambda grounded: _generate(prompt, model, timeout_ms, grounded))

    if clock() < _blocked_until:
        # 최근에 막혔다. 5.5초를 또 버리지 않는다.
        response = call(False)
        return response.text or "", [], extract_usage(response)

    try:
        response = call(True)
    except Exception as exc:
        if not _grounding_blocked(exc):
            raise
        # 검색 도구만 막힌 것이다. 자료 밖 질문에 답하는 일은 그대로 한다.
        logger.info("검색 그라운딩을 쓸 수 없다 — 검색 없이 답한다: %s", str(exc)[:120])
        _blocked_until = clock() + GROUNDING_COOLDOWN_S
        response = call(False)
        return response.text or "", [], extract_usage(response)

    return response.text or "", extract_sources(response), extract_usage(response)
