"""OpenAI 어댑터 — 캐시 문턱을 다른 환경에서 재보기 위해 붙였다.

**왜 필요한가.** §7-1의 결론은 "암묵 캐시 최소 토큰 문턱이 5,118~5,977 사이라
5주차(2,342토큰)는 캐시가 0%였다"다. 그런데 이 설명은 **한 업체에서만 확인된
상태**다. OpenAI는 문서상 자동 캐시 문턱이 1,024 토큰이라 우리 두 주차가 모두
그 위에 있다. 같은 계층 구조·같은 프롬프트로 재보면 판정할 수 있다:

    문턱을 넘는 환경에서 5주차가 캐시되면  → 계층화는 맞았고, 못 걸린 건 크기 탓
    그래도 안 되면                        → 우리 계층 구성 자체에 문제가 있다

**답변 품질을 재려고 붙인 것이 아니다.** 모델을 바꾸면 근거 성립률 100%가
서 있는 기반이 바뀌고, 그건 이 프로젝트의 최우선 규율("성립률을 희생하는
개선은 채택하지 않는다")에 걸린다. 이 어댑터의 용도는 **캐시 관측**이다.

**mercury.py와 같은 모양이다** — Mercury API가 OpenAI 호환이라 요청 본문이
사실상 같다. 스키마 변환은 `mercury.to_json_schema`를 그대로 쓴다(같은 뜻을 두
벌 적어두면 한쪽만 고쳐서 어긋난다). OpenAI 호환 업체가 셋이 되면 그때 공용
모듈로 빼는 게 맞다 — 둘일 때 미리 빼면 추상화가 한쪽에 치우친다.
"""
import os

from qna.services.mercury import to_json_schema

DEFAULT_BASE_URL = "https://api.openai.com/v1"

# 이 접두어로 시작하는 모델을 이쪽으로 보낸다. 추론 모델(o-시리즈)은 넣지 않았다 —
# 이 서비스의 전제가 "수업 중 몇 초"라 애초에 후보가 아니고, 넣어두면 실수로
# 부를 자리가 생긴다.
MODEL_PREFIX = "gpt"


def handles(model):
    """이 모델을 우리가 맡는가. 호출부는 업체를 몰라도 된다."""
    return bool(model) and model.startswith(MODEL_PREFIX)


def check_credentials():
    """키가 있는가. 없으면 RuntimeError.

    30문항을 다 태우고 나서 "키가 없습니다"를 보는 건 낭비다. 부르는 쪽이
    시작 전에 판다 — mercury·gemini와 같은 규율.
    """
    if not os.environ.get("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY가 없습니다. platform.openai.com에서 "
                           "발급받으세요 (ChatGPT Plus 구독과는 별개입니다).")


def _usage(payload):
    """{prompt_tokens, cached_tokens, output_tokens}. 없으면 0.

    캐시된 토큰은 `usage.prompt_tokens_details.cached_tokens`에 온다 — 이 값이
    이 어댑터를 붙인 이유 전부다. 없으면 0으로 두되, 0과 "잰 적 없음"을 구별하는
    일은 부르는 쪽(cache_probe)이 한다.
    """
    usage = payload.get("usage") or {}
    details = usage.get("prompt_tokens_details") or {}
    return {
        "prompt_tokens": usage.get("prompt_tokens") or 0,
        "cached_tokens": details.get("cached_tokens") or 0,
        "output_tokens": usage.get("completion_tokens") or 0,
    }


def call_contents(contents, model, timeout_ms=60_000, post=None, schema=None,
                  cache_key=None):
    """(응답 텍스트, usage). contents는 build_contents가 만든 [(종류, 내용)].

    post는 테스트가 갈아끼우는 자리다 — 키 없이 배선을 시험한다.

    cache_key를 주면 `prompt_cache_key`로 보낸다. 같은 앞부분을 쓰는 요청을 같은
    캐시로 몰아주는 값인데, 우리 계층 구조에서 1~3층(전역·수업·주차+자료)은 같은
    수업·같은 주차면 글자까지 같으므로 바로 맞물린다. 안 주면 보내지 않는다 —
    빈 키를 보내면 관계없는 요청이 한 캐시로 몰린다.
    """
    if any(kind == "pdf" for kind, _ in contents):
        # 조용히 텍스트만 보내면 결과 파일에 '자료 원본 동봉'으로 기록돼
        # before/after 비교가 거짓이 된다. 크게 터뜨린다 — mercury와 같은 판단.
        raise ValueError("OpenAI 경로는 아직 PDF 원본을 받지 않습니다. --with-pdf를 빼세요.")

    check_credentials()
    api_key = os.environ["OPENAI_API_KEY"]

    if post is None:
        import httpx
        post = httpx.post

    if schema is None:
        from qna.services.answer import RESPONSE_SCHEMA

        schema = RESPONSE_SCHEMA

    prompt = "".join(payload for kind, payload in contents if kind == "text")
    base_url = os.environ.get("OPENAI_BASE_URL", DEFAULT_BASE_URL).rstrip("/")

    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "grounded_answer", "strict": True,
                            "schema": to_json_schema(schema)},
        },
    }
    if cache_key:
        body["prompt_cache_key"] = cache_key

    response = post(
        f"{base_url}/chat/completions",
        json=body,
        headers={"Authorization": f"Bearer {api_key}",
                 "Content-Type": "application/json"},
        timeout=timeout_ms / 1000,
    )
    response.raise_for_status()
    payload = response.json()

    choices = payload.get("choices") or []
    text = (choices[0].get("message", {}).get("content") or "") if choices else ""
    return text, _usage(payload)
