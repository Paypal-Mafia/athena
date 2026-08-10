"""수업이 끝났을 때의 요약과, 아카이브에 올릴 질문 재작성.

한 번의 모델 호출로 둘을 함께 받는다. 같은 대화를 두 번 읽힐 이유가 없다.

**왜 재작성이 필요한가.** 대화가 되면 "그럼 왜 O(n)이야?" 같은 조각이 생기는데,
이걸 그대로 선배 질문 아카이브에 쌓으면 맥락 없이 보는 후배에게 아무 뜻도
주지 못한다. 아카이브는 이 서비스 차별점의 절반이라, 대화를 붙이면서 그걸
지키는 것이 이 파일의 목적이다.

**왜 세션 요약 한 덩어리로 뭉치지 않는가.** 아카이브의 힘은 질문 빈도에서
나온다("이 질문 ×7" = 다들 여기서 막힌다). 한 덩어리로 요약하면 그 신호가
죽는다. 그래서 질문 단위를 유지한 채 각각을 독립적으로 읽히게 다시 쓴다.

재작성은 이 기능에서 가장 위험한 부분이다 — 모델이 뜻을 바꿔 쓰면 후배에게
틀린 질문이 유산으로 남는다. 값싼 방어선(keep_rewrite)을 두되, 진짜 판정은
2주 도그푸딩에서 사람이 한다.
"""
import json
import logging
import os

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-3.1-flash-lite"

# 재작성이 원본보다 이 배수를 넘으면 없던 내용을 붙인 것으로 본다.
MAX_REWRITE_RATIO = 3
# 이보다 짧으면 아카이브에서 아무 뜻도 못 준다.
MIN_REWRITE_CHARS = 6

RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "summary": {"type": "STRING", "description": "오늘 주고받은 내용을 학생이 다시 볼 수 있게 정리한 글"},
        "questions": {
            "type": "ARRAY",
            "description": "아카이브에 남길 가치가 있는 질문만. 사소하거나 중복인 것은 넣지 않는다",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "original_index": {"type": "INTEGER", "description": "몇 번째 질문인지 (0부터)"},
                    "rewritten": {
                        "type": "STRING",
                        "description": "앞 대화를 모르는 사람이 읽어도 뜻이 통하도록 다시 쓴 질문",
                    },
                },
                "required": ["original_index", "rewritten"],
            },
        },
    },
    "required": ["summary", "questions"],
}


def keep_rewrite(original, rewritten):
    """재작성문을 아카이브에 올려도 되는가.

    뜻이 맞는지를 기계로 판정할 방법은 없다. 명백히 잘못된 것만 걸러낸다 —
    비었거나, 너무 짧아 뜻을 못 주거나, 원본보다 지나치게 길어 없던 내용을
    붙인 경우.
    """
    text = (rewritten or "").strip()
    if len(text) < MIN_REWRITE_CHARS:
        return False
    if len(text) > max(len(original or ""), MIN_REWRITE_CHARS) * MAX_REWRITE_RATIO:
        return False
    return True


def build_prompt(conversation, turns):
    listed = "\n".join(f"[{i}] 학생: {question}\n    답변: {answer}"
                       for i, (question, answer) in enumerate(turns))
    offering = conversation.class_offering
    return (
        f"'{offering.name}' 수업({offering.professor} 교수) {conversation.week}주차 "
        f"수업에서 한 학생이 주고받은 문답입니다.\n\n"
        f"=== 오늘의 문답 ===\n{listed}\n=== 끝 ===\n\n"
        f"두 가지를 해주세요.\n"
        f"1. summary: 이 학생이 오늘 무엇을 묻고 무엇을 알게 됐는지, 나중에 다시 "
        f"읽어볼 수 있게 정리하세요. 자료에 없던 내용을 보태지 마세요.\n"
        f"2. questions: 이 문답 중 **다음 학기 후배가 봐도 도움이 될 질문**만 고르세요.\n"
        f"   - 인사말·감사·중복 질문은 빼세요.\n"
        f"   - 고른 질문은 앞 대화를 모르는 사람이 읽어도 뜻이 통하게 다시 쓰세요. "
        f"예: '그럼 왜 O(n)이야?' → 'build-heap이 왜 O(n)인가요?'\n"
        f"   - 원 질문의 뜻을 바꾸지 마세요. 없던 내용을 보태지 마세요.\n"
        f"   - original_index는 위 목록의 번호입니다."
    )


def _call_model(prompt):
    """실제 LLM 호출. 테스트는 이 함수를 monkeypatch로 갈아끼운다."""
    from google import genai
    from google.genai import types

    client = genai.Client(
        api_key=os.environ["GEMINI_API_KEY"],
        http_options={"timeout": 60_000},  # ms — 요약은 답변보다 길게 걸린다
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


def summarize(conversation):
    """{"summary", "rewrites": {질문id: 재작성문}, "dropped": [질문id]} 또는 None.

    실패하면 None을 돌려준다 — 요약이 안 돼도 대화 자체는 멀쩡해야 한다.
    """
    questions = list(conversation.questions
                     .filter(answer__isnull=False)
                     .select_related("answer")
                     .order_by("created_at", "id"))
    if not questions:
        return None
    if not os.environ.get("GEMINI_API_KEY"):
        logger.info("GEMINI_API_KEY가 없어 요약을 생성하지 않는다.")
        return None

    turns = [(question.content, question.answer.content) for question in questions]
    try:
        raw = _call_model(build_prompt(conversation, turns))
        data = json.loads(raw)
    except Exception:
        logger.exception("요약 생성 실패 — 대화는 그대로 둔다.")
        return None
    if not isinstance(data, dict):
        return None

    text = str(data.get("summary") or "").strip()
    if not text:
        return None

    rewrites = {}
    for item in data.get("questions") or []:
        if not isinstance(item, dict):
            continue
        index = item.get("original_index")
        if not isinstance(index, int) or not 0 <= index < len(questions):
            continue  # 없는 질문을 가리켰다 — 엉뚱한 질문에 덮어쓰지 않는다
        question = questions[index]
        rewritten = str(item.get("rewritten") or "").strip()
        if keep_rewrite(question.content, rewritten):
            rewrites[question.id] = rewritten

    dropped = [question.id for question in questions if question.id not in rewrites]
    return {"summary": text, "rewrites": rewrites, "dropped": dropped}
