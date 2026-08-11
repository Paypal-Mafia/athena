"""답변 품질을 재는 잣대.

**왜 이걸 먼저 만드는가.** 지금까지 품질 근거는 스파이크에서 손으로 센 숫자뿐이다.
프롬프트를 고칠 때마다 무엇이 좋아지고 무엇이 나빠졌는지 알 방법이 없었다.
캐싱은 "품질은 그대로 두고 빨라졌다"를 주장해야 하고, 멀티모달은 "정확도가
올랐다"를 주장해야 한다. 둘 다 잣대가 먼저 있어야 성립하는 문장이다.

**지표 중 근거 성립률이 가장 값지다.** 정답지가 필요 없고, 자동이고, 무엇보다
환각의 직접 신호다 — 모델이 자료에 없는 문장을 지어내면 원문에서 되찾을 수
없다. 화면에 근거를 칠하려고 만든 `locate_evidence`가 그대로 검증기가 된다.

**비율의 분모를 유형별로 다르게 잡는다.** '자료에 없습니다'는 근거 성립 실패가
아니라 거절이 옳았는지의 문제다. 하나로 뭉치면 두 신호가 서로를 가린다.
"""
import json
import logging
import math
import re
import time
from pathlib import Path

from qna.services.material import locate_evidence

logger = logging.getLogger(__name__)

# 무료 티어가 분당 15회다. 30문항을 연달아 돌리면 반드시 걸린다.
_QUOTA_MARKS = ("429", "RESOURCE_EXHAUSTED")
_RETRY_DELAY = re.compile(r"retryDelay['\"]?\s*:\s*['\"](\d+)")
DEFAULT_BACKOFF = 8

# general: 자료에 답이 있는 일반 질문 / followup: 앞 문답이 있어야 뜻이 통하는 질문
# trap: 자료에 없어서 거절해야 하는 질문 / visual: 표·수식·의사코드에 답이 있는 질문
KINDS = ("general", "followup", "trap", "visual")

# 근거를 대야 마땅한 유형. trap만 예외다.
GROUNDED_KINDS = ("general", "followup", "visual")

# ── 충실도 심판 ──────────────────────────────────────────────
#
# 기존 지표 넷 중 어느 것도 답변이 부실한 것에 벌점을 주지 않는다. answer_accuracy는
# 부분문자열 매칭이라 키워드 든 한 줄이 만점이다 — 짧을수록 유리한 잣대 위에서
# 튜닝해 온 것이 답변이 한 줄로 나온 이유다.
#
# **점수를 매기게 하지 않는다.** "잘 썼는가"를 물으면 심판은 긴 답에 후해지고,
# 그러면 "길게 쓰라고 시켰더니 심판이 길다고 칭찬한다"는 순환이 되어 지표가 뜻을
# 잃는다. 문항별로 담겨야 할 요소를 미리 적어두고 **몇 개를 담았는지만** 센다.
# 요소 목록 자체가 "자료에 있는 만큼"의 상한이 되므로, 길게만 쓴 답은 점수가 안 오른다.

JUDGE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "present": {
            "type": "ARRAY",
            "description": "요소 목록과 같은 순서로, 각 요소가 답변에 담겼는지",
            "items": {"type": "BOOLEAN"},
        },
    },
    "required": ["present"],
}


def build_judge_prompt(elements, answer):
    """심판에게 보낼 프롬프트. 요소 목록과 답변만 싣는다.

    자료 전문을 싣지 않는다. 심판이 할 일은 "답변에 이 요소가 있는가"이고,
    "요소가 자료에 있는가"는 요소를 적을 때 사람이 이미 판단한 것이다.
    """
    listed = "\n".join(f"{i}. {text}" for i, text in enumerate(elements, start=1))
    return (
        "학생 답변에 아래 요소가 담겼는지 판단하세요.\n\n"
        "- 길이·문체·친절함을 평가하지 마세요. 각 요소의 내용이 답변에 있는지만 봅니다.\n"
        "- 표현이 달라도 뜻이 같으면 담긴 것으로 봅니다.\n"
        "- 요소 목록과 같은 순서로 present 배열을 채웁니다.\n\n"
        f"=== 요소 ===\n{listed}\n=== 끝 ===\n\n"
        f"=== 학생 답변 ===\n{answer}\n=== 끝 ==="
    )


def judge_completeness(elements, answer, ask_judge):
    """담긴 요소 수 / 전체 요소 수. 못 재면 None.

    **심판 호출을 주입받는다.** run_suite가 ask를 주입받는 것과 같은 규율이다 —
    이 모듈이 LLM을 직접 부르면 평가 테스트가 API 키 없이 못 돈다.

    실패는 전부 None이다. 0.0으로 내면 '전부 놓쳤다'로 읽히고, 예외를 던지면
    관측이 본 평가를 죽인다(_blank와 같은 원칙).
    """
    if not elements:
        return None
    try:
        present = json.loads(ask_judge(build_judge_prompt(elements, answer or "")))["present"]
    except Exception as exc:  # noqa: BLE001
        logger.warning("심판 호출·해석 실패 (%s) — 충실도를 재지 않는다.", exc)
        return None
    if (not isinstance(present, list) or len(present) != len(elements)
            or not all(isinstance(hit, bool) for hit in present)):
        # 짝을 못 맞춘 답, 혹은 참·거짓이 아닌 값(예: 문자열 "false")으로 비율을
        # 내면 그 숫자가 거짓이 된다 — 문자열은 빈 것만 빼고 다 참으로 셌을
        # 것이다.
        logger.warning("심판이 요소 %d개에 %r을 답했다 — 충실도를 재지 않는다.",
                       len(elements), present)
        return None
    return sum(1 for hit in present if hit) / len(elements)


def _percentile(values, ratio):
    """nearest-rank. 문항이 30개 규모라 보간하면 없는 값을 지어내게 된다."""
    if not values:
        return None
    ordered = sorted(values)
    index = max(math.ceil(ratio * len(ordered)) - 1, 0)
    return ordered[min(index, len(ordered) - 1)]


def _rate(hits):
    """해당 없음(None)을 뺀 비율. 분모가 없으면 None.

    0.0으로 내면 '전부 틀렸다'로 읽힌다. 잰 적이 없는 것과는 다르다.
    """
    counted = [hit for hit in hits if hit is not None]
    if not counted:
        return None
    return sum(1 for hit in counted if hit) / len(counted)


def _mean(values):
    """None을 뺀 평균. 값이 없으면 None — _rate와 같은 규율이다.

    비율이 아니라 평균인 것이 요점이다. 충실도는 참/거짓이 아니라 0~1 사이의
    값이고, 문항별 비율의 평균이어야 요소가 많은 문항이 지표를 지배하지 않는다.
    """
    counted = [value for value in values if value is not None]
    if not counted:
        return None
    return sum(counted) / len(counted)


def _flat(text):
    """공백을 지운 비교용 문자열. 추출된 PPT 텍스트는 띄어쓰기가 제멋대로다."""
    return re.sub(r"\s+", "", text or "")


def score_answer(spec, answer):
    """정답 규칙에 비추어 답변 내용이 맞는가. 규칙이 없으면 None.

    30문항 전부에 정답 문자열을 붙이는 건 과하다 — 자유 서술이라 표현이 갈린다.
    다만 **틀림이 명확한 문항**에는 붙여야 한다. 기준선에서 원문 ⌊i/2⌋를 모델이
    'i/2'로 답한 게 근거 지표 셋 어디에도 안 걸렸다. 그 구멍을 이 함수가 메운다.

    all: 전부 들어 있어야 / any: 하나라도 있어야 / none: 하나도 없어야
    """
    if not spec:
        return None
    text = _flat(answer)

    if any(_flat(want) not in text for want in spec.get("all") or []):
        return False
    options = spec.get("any") or []
    if options and not any(_flat(want) in text for want in options):
        return False
    if any(_flat(bad) in text for bad in spec.get("none") or []):
        return False
    return True


def with_retry(ask, retries=3, sleep=time.sleep):
    """할당량 초과만 기다렸다 다시 시도한다.

    다른 오류까지 재시도로 덮으면 프롬프트 버그가 '가끔 실패'로 위장돼 원인이
    안 보인다. 대기 시간은 서버가 알려준 retryDelay를 그대로 쓴다 — 우리가
    임의로 정한 값보다 정확하다.

    **인자 개수를 가리지 않는다.** `ask(week, question, history)`뿐 아니라
    `judge(prompt)`처럼 인자가 하나뿐인 호출도 감쌀 수 있어야 한다 — 심판이
    `ask`보다 호출 빈도가 낮지 않은데(오히려 문항당 하나씩 더 붐), 감싸지
    않으면 할당량 429를 유일하게 기다리지 않는 호출자가 되어 지표가 조용히
    편향된다.
    """
    def wrapped(*args):
        for attempt in range(retries):
            try:
                return ask(*args)
            except Exception as exc:  # noqa: BLE001
                message = str(exc)
                if not any(mark in message for mark in _QUOTA_MARKS):
                    raise
                if attempt == retries - 1:
                    raise
                found = _RETRY_DELAY.search(message)
                wait = int(found.group(1)) if found else DEFAULT_BACKOFF
                logger.info("할당량 초과 — %d초 기다린다 (%d/%d)", wait, attempt + 1, retries)
                sleep(wait)
        raise RuntimeError("도달할 수 없음")  # pragma: no cover

    return wrapped


def _blank(case, error):
    """터진 문항. 어느 지표의 분모에도 넣지 않는다.

    실패를 0점으로 세면 모델이 억울하게 나빠 보이고, 통째로 버리면 30문항을
    다시 돌려야 한다.
    """
    return {"id": case.get("id"), "kind": case.get("kind", "general"),
            "grounded": None, "page_correct": None, "refused_correctly": None,
            "answer_correct": None, "completeness": None, "latency_ms": None,
            "prompt_tokens": None, "cached_tokens": None, "error": str(error)}


def score_case(case, outcome, pages, completeness=None):
    """문항 하나의 채점. 해당 없는 지표는 None으로 둔다.

    outcome은 모델이 낸 **그대로**여야 한다. 서비스가 없는 페이지를 걸러낸 뒤의
    값을 넣으면 '페이지를 지어냈다'는 신호가 '근거 없음'으로 위장된다.

    completeness는 **밖에서 재서 넣는다.** 이 함수는 순수해야 하고(문자열 매칭만
    한다) 심판은 LLM 호출이다. run_suite가 judge를 받아 여기 넘긴다.
    """
    kind = case.get("kind", "general")
    page = outcome.get("evidence_page") or 0
    quote = (outcome.get("evidence_quote") or "").strip()
    claimed = bool(page) and bool(quote)

    if not claimed:
        grounded = None
    elif page not in pages:
        # 없는 페이지를 가리켰다. 근거 없음이 아니라 지어낸 것이다.
        grounded = False
    else:
        grounded = bool(locate_evidence(pages[page], quote))

    expected = case.get("expect_pages") or []
    page_correct = (page in expected) if (expected and claimed) else (
        False if expected else None)

    refused_correctly = (not claimed) if kind == "trap" else None

    return {
        "id": case.get("id"),
        "kind": kind,
        "grounded": grounded,
        "page_correct": page_correct,
        "refused_correctly": refused_correctly,
        "answer_correct": score_answer(case.get("expect_answer"), outcome.get("answer")),
        "completeness": completeness,
        "latency_ms": outcome.get("latency_ms"),
        "prompt_tokens": outcome.get("prompt_tokens"),
        "cached_tokens": outcome.get("cached_tokens"),
        "answer": outcome.get("answer", ""),
        "evidence_page": page,
        "evidence_quote": quote,
        # 캐스케이드에서 실제로 몇 번 물었는가. 되묻기 비율이 곧 이 설계의 값이다.
        "models_used": outcome.get("models_used"),
        "error": None,
    }


def _summarize(scores):
    latencies = [s["latency_ms"] for s in scores if s.get("latency_ms") is not None]
    prompt_tokens = [s["prompt_tokens"] for s in scores if s.get("prompt_tokens")]
    cached = [s["cached_tokens"] or 0 for s in scores if s.get("prompt_tokens")]
    return {
        "count": len(scores),
        "grounding_rate": _rate([s["grounded"] for s in scores]),
        "page_accuracy": _rate([s["page_correct"] for s in scores]),
        "refusal_accuracy": _rate([s["refused_correctly"] for s in scores]),
        "answer_accuracy": _rate([s.get("answer_correct") for s in scores]),
        # 담겨야 할 요소를 몇 할 담았는가. 문항별 비율의 평균이다 — 합으로 세면
        # 요소가 많은 문항이 지표를 지배한다.
        "completeness_rate": _mean([s.get("completeness") for s in scores]),
        # 심판이 429 등으로 일부 문항만 답했을 때, 몇 문항으로 낸 비율인지가
        # 요약 어디에도 없으면 before/after 비교가 서로 다른 부분집합 위에서
        # 이뤄져도 알 길이 없다. 분모를 그대로 드러낸다.
        "completeness_count": sum(1 for s in scores if s.get("completeness") is not None),
        "latency_p50": _percentile(latencies, 0.50),
        "latency_p95": _percentile(latencies, 0.95),
        "prompt_tokens_avg": (sum(prompt_tokens) / len(prompt_tokens)
                              if prompt_tokens else None),
        # 캐시가 프롬프트의 몇 할을 덮었는가. 계획 B의 before/after가 이 값으로 갈린다.
        "cache_hit_ratio": (sum(cached) / sum(prompt_tokens)
                            if prompt_tokens and sum(prompt_tokens) else None),
    }


def load_suite(path):
    """문항 세트를 읽고 검사한다. 어긋나면 ValueError로 크게 터뜨린다.

    세트가 조용히 망가지면 지표는 계속 나오는데 뜻이 없다. 틀린 잣대는 없는
    잣대보다 나쁘므로, 여기서 막는다.
    """
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    cases = data.get("cases") or []

    seen = set()
    for case in cases:
        case_id = case.get("id")
        if not case_id or case_id in seen:
            raise ValueError(f"문항 id가 비었거나 겹칩니다: {case_id!r}")
        seen.add(case_id)

        kind = case.get("kind")
        if kind not in KINDS:
            raise ValueError(f"[{case_id}] 모르는 kind입니다: {kind!r} (가능: {KINDS})")

        expected = case.get("expect_pages") or []
        if kind == "trap" and expected:
            raise ValueError(f"[{case_id}] 함정 문항에는 expect_pages가 없어야 합니다.")
        if kind != "trap" and not expected:
            raise ValueError(f"[{case_id}] expect_pages가 없으면 채점할 수 없습니다.")

        if kind == "followup" and not (case.get("context") or []):
            raise ValueError(f"[{case_id}] followup인데 context가 없습니다. "
                             f"맥락 없는 후속 질문은 그냥 일반 질문입니다.")

        # 거절이 정답인 문항에는 담을 요소가 없다. 있으면 충실도를 재려 들고,
        # 잘 거절한 답이 0점을 받는다.
        if kind == "trap" and case.get("expect_elements"):
            raise ValueError(f"[{case_id}] 함정 문항에는 expect_elements가 "
                             f"없어야 합니다. 거절이 정답입니다.")

        # 대괄호를 빠뜨려 문자열 하나로 적으면(앞으로 있을 문항 작성에서 흔한
        # 실수) build_judge_prompt가 글자를 하나씩 번호 매겨 심판에게 묻는다.
        # 심판이 우연히 글자 수만큼 불리언을 돌려주면 길이 검사를 통과해
        # 무의미한 비율이 completeness_rate에 섞여 들어간다.
        elements = case.get("expect_elements")
        if elements is not None and (
                not isinstance(elements, list)
                or not all(isinstance(item, str) for item in elements)):
            raise ValueError(f"[{case_id}] expect_elements는 문자열의 리스트여야 "
                             f"합니다: {elements!r}")

    return data


def run_suite(cases, materials, ask, judge=None):
    """문항을 차례로 물어 채점 결과 목록을 돌려준다.

    ask(week, question, history) -> outcome. 모델 호출을 밖에서 주입받는 이유는
    이 루프가 모델·프롬프트 구성과 무관해야 하기 때문이다 — 계획 D에서 다른
    생성 방식으로 갈아끼울 때 여기를 건드리지 않는다.

    judge(prompt) -> JSON 문자열. 주면 문항마다 충실도를 잰다. **기본은 안 부른다** —
    문항당 호출이 하나 늘어 무료 티어 할당량에 두 배로 빨리 걸린다.
    """
    scores = []
    for case in cases:
        try:
            history = []
            # 맥락 질문은 이력을 만들기 위한 무대 장치다. 채점하지 않는다.
            for prior in case.get("context") or []:
                prior_outcome = ask(case["week"], prior, list(history))
                history.append((prior, prior_outcome.get("answer", "")))

            outcome = ask(case["week"], case["question"], list(history))
            completeness = (
                judge_completeness(case.get("expect_elements"),
                                   outcome.get("answer", ""), judge)
                if judge else None)
            scores.append(score_case(case, outcome, materials[case["week"]],
                                     completeness))
        except Exception as exc:  # noqa: BLE001 — 한 문항의 실패로 전체를 버리지 않는다
            logger.warning("[%s] 평가 실패: %s", case.get("id"), exc)
            scores.append(_blank(case, exc))
    return scores


def aggregate(scores):
    """전체 요약 + 유형별 요약.

    유형별을 따로 내는 이유: 멀티모달이 좋아지는 곳은 수식·표 문항(visual)인데,
    전체 평균에 섞으면 8문항의 향상이 22문항에 희석돼 안 보인다.
    """
    scores = list(scores)
    summary = _summarize(scores)
    summary["by_kind"] = {
        kind: _summarize([s for s in scores if s["kind"] == kind])
        for kind in KINDS if any(s["kind"] == kind for s in scores)
    }
    return summary
