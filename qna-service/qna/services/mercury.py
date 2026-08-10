"""Mercury(Inception Labs) diffusion 언어 모델 어댑터 — 계획 D.

**왜 필요한가.** Gemini 쪽에는 diffusion LM이 없다 — 이 키로 보이는 모델 58종
전체를 훑어 확인했다. Mercury가 지금 상용으로 굴러가는 유일한 dLLM이고,
토큰을 하나씩 이어 붙이는 대신 **병렬로 채워 넣어** 훨씬 빠르다고 주장한다.
그 주장을 우리 30문항·6지표로 재보는 것이 계획 D다.

**왜 붙이기 쉬운가.** API가 OpenAI 호환이라 REST 한 방이면 된다. 새 의존성도
필요 없다 — httpx는 google-genai가 이미 끌고 온다.

**무엇을 재려는가.** 속도가 아니라 **인용 정확도**다. 병렬 디코딩이 "자료의 한
구간을 글자 그대로 옮기기"에 유리한지 불리한지 알려진 바가 없고, 우리 근거
성립률 100%가 거기 걸려 있다. 판정 기준을 미리 못 박는다 —
**성립률이 떨어지면 속도가 얼마든 채택하지 않는다.**

    INCEPTION_API_KEY=... python manage.py evaluate \
        --set qna/eval/algorithms-week5-6.json --class-id <id> --owner <학번> \
        --model mercury-2 --label diffusion
"""
import os

DEFAULT_BASE_URL = "https://api.inceptionlabs.ai/v1"

# 이 접두어로 시작하는 모델은 Gemini가 아니라 이쪽으로 보낸다.
MODEL_PREFIX = "mercury"


def handles(model):
    """이 모델을 우리가 맡는가. 호출부는 업체를 몰라도 된다."""
    return bool(model) and model.startswith(MODEL_PREFIX)


def to_json_schema(schema):
    """Gemini 스타일 스키마(OBJECT/STRING)를 표준 JSON Schema로 옮긴다.

    같은 뜻을 두 벌로 적어두면 한쪽만 고쳐서 어긋난다. 그래서 새로 쓰지 않고
    answer.RESPONSE_SCHEMA를 그대로 변환한다 — 스키마의 원본은 하나다.

    strict 모드는 additionalProperties: false를 요구한다. 안 붙이면 요청 자체가
    거부된다.
    """
    if not isinstance(schema, dict):
        return schema

    converted = {}
    for key, value in schema.items():
        if key == "type":
            converted["type"] = str(value).lower()
        elif key == "properties":
            converted["properties"] = {name: to_json_schema(sub)
                                       for name, sub in value.items()}
        elif key == "items":
            converted["items"] = to_json_schema(value)
        else:
            converted[key] = value

    if converted.get("type") == "object":
        converted.setdefault("additionalProperties", False)
    return converted


def check_credentials():
    """키가 있는가. 없으면 RuntimeError.

    30문항을 다 태우고 나서 "키가 없습니다"를 30번 보는 건 낭비다. 부르는 쪽이
    시작 전에 판다.
    """
    if not os.environ.get("INCEPTION_API_KEY"):
        raise RuntimeError("INCEPTION_API_KEY가 없습니다. "
                           "platform.inceptionlabs.ai에서 발급받으세요.")


def _usage(payload):
    """{prompt_tokens, cached_tokens, output_tokens}. 없으면 0 — 관측이 본
    기능을 터뜨리면 안 된다는 Gemini 쪽과 같은 판단."""
    usage = payload.get("usage") or {}
    details = usage.get("prompt_tokens_details") or {}
    return {
        "prompt_tokens": usage.get("prompt_tokens") or 0,
        "cached_tokens": details.get("cached_tokens") or 0,
        "output_tokens": usage.get("completion_tokens") or 0,
    }


def call_contents(contents, model, timeout_ms=60_000, post=None, schema=None):
    """(응답 텍스트, usage). contents는 build_contents가 만든 [(종류, 내용)].

    post는 테스트가 갈아끼우는 자리다 — 키 없이 배선을 시험한다.

    schema를 주면 그것을 받는다. 기본은 answer.RESPONSE_SCHEMA — 스키마의 원본을
    한 곳에 두려는 것이고, 인용을 다른 방식으로 받아 볼 때(줄 고르기)만 갈아끼운다.
    """
    if any(kind == "pdf" for kind, _ in contents):
        # 조용히 텍스트만 보내면 결과 파일에 '자료 원본 동봉'으로 기록돼
        # before/after 비교가 거짓이 된다. 크게 터뜨린다.
        raise ValueError("Mercury 경로는 PDF 원본을 받지 않습니다. --with-pdf를 빼세요.")

    check_credentials()
    api_key = os.environ["INCEPTION_API_KEY"]

    if post is None:
        import httpx
        post = httpx.post

    if schema is None:
        from qna.services.answer import RESPONSE_SCHEMA

        schema = RESPONSE_SCHEMA

    prompt = "".join(payload for kind, payload in contents if kind == "text")
    base_url = os.environ.get("INCEPTION_BASE_URL", DEFAULT_BASE_URL).rstrip("/")

    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "grounded_answer", "strict": True,
                            "schema": to_json_schema(schema)},
        },
    }
    # 속도가 이 모델의 주장이라, 무엇을 기준으로 쟀는지가 중요하다. 우리가 비교하는
    # Gemini flash-lite는 추론 단계가 없는 빠른 모델이므로 같은 조건으로 맞춘다.
    effort = os.environ.get("MERCURY_REASONING_EFFORT")
    if effort:
        body["reasoning_effort"] = effort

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
