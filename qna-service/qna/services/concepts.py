"""아카이브를 페이지가 아니라 **개념**으로 묶는다.

**왜 필요한가.** 이 서비스의 차별점 문장은 "선배들은 이 주차 이 페이지에서 이런
질문을 많이 했어요"인데, 페이지 번호는 약한 축이다 — 교수가 슬라이드 세 장을
끼우면 통째로 어긋나고, 학기가 다르면 진도도 밀린다. 개념으로 묶으면
"선배들은 **힙 순서 속성**에서 막혔다"가 되어 판본·학기·교수를 건너뛴다.

**왜 임베딩으로 묶지 않는가.** 우리는 근거 하이라이트에 임베딩을 쓰지 않기로 했다
— "그 자리에 있다"는 보증이 "비슷한 데가 있다"로 약해지기 때문이다. 여기는 층이
다르다. **아카이브 분류는 보증과 무관하다.** 다만 그 구분을 흐리지 않으려고,
분류에도 근거가 되는 자료 전문을 함께 넣어 모델이 **이 주차 자료에 실제로 있는
개념**만 쓰게 한다.

**스키마를 아직 안 바꾼다.** 개념을 어디에 저장할지는 이 분류가 쓸 만한지 본 뒤에
정할 일이다. 지금은 리포트로만 낸다 — `manage.py concepts`.
"""
import json
import logging
import os

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-3.1-flash-lite"

RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "concepts": {
            "type": "ARRAY",
            "description": "이 주차 자료에 실제로 나오는 개념. 질문이 하나도 없는 개념은 넣지 않는다",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "name": {
                        "type": "STRING",
                        "description": "자료에 적힌 용어 그대로. 예: '힙 순서 속성', 'upHeap'",
                    },
                    "questions": {
                        "type": "ARRAY",
                        "description": "이 개념에서 막혀서 나온 질문의 번호 (0부터)",
                        "items": {"type": "INTEGER"},
                    },
                },
                "required": ["name", "questions"],
            },
        },
    },
    "required": ["concepts"],
}


def build_prompt(offering, week, pages, questions):
    """자료 전문과 질문 목록을 한 번에 준다.

    **아카이브용 질문(archive_text)을 쓴다.** 대화 중 나온 "그럼 왜 O(n)이야?"를
    그대로 넣으면 모델이 무슨 개념인지 알 방법이 없다. 재작성된 판이 있으면 그것이
    이 분류가 다루려는 대상이기도 하다.
    """
    material = "\n".join(f"[p.{number}] {text}"
                         for number, text in sorted(pages.items()))
    listed = "\n".join(f"[{i}] {question.archive_text}"
                       for i, question in enumerate(questions))
    return (
        f"'{offering.name}' 수업({offering.professor} 교수) {week}주차 강의자료와, "
        f"학생들이 그 주차에 실제로 물어본 질문 목록입니다.\n\n"
        f"=== 강의자료 ===\n{material}\n=== 끝 ===\n\n"
        f"=== 질문 ===\n{listed}\n=== 끝 ===\n\n"
        f"질문을 **개념 단위로** 묶어주세요.\n"
        f"- 개념 이름은 **강의자료에 적힌 용어 그대로** 쓰세요. 자료에 없는 말을 "
        f"지어내지 마세요.\n"
        f"- 한 질문은 가장 잘 맞는 개념 하나에만 넣으세요.\n"
        f"- 어느 개념에도 안 맞는 질문(시험 범위·공지 등)은 아무 데도 넣지 마세요.\n"
        f"- 질문이 하나도 없는 개념은 만들지 마세요."
    )


def _call_model(prompt):
    """실제 LLM 호출. 테스트는 이 함수를 monkeypatch로 갈아끼운다."""
    from google import genai
    from google.genai import types

    client = genai.Client(
        api_key=os.environ["GEMINI_API_KEY"],
        http_options={"timeout": 60_000},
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


def group_by_concept(offering, week, pages, questions):
    """{"concepts": [{"name", "question_ids"}], "untagged": [id]} 또는 None.

    실패하면 None이다 — 분류가 안 돼도 아카이브 자체는 멀쩡해야 한다.
    """
    if not questions:
        return None
    if not os.environ.get("GEMINI_API_KEY"):
        logger.info("GEMINI_API_KEY가 없어 개념 분류를 하지 않는다.")
        return None

    try:
        data = json.loads(_call_model(build_prompt(offering, week, pages, questions)))
    except Exception:
        logger.exception("개념 분류 실패 — 아카이브는 그대로 둔다.")
        return None
    if not isinstance(data, dict):
        return None

    grouped, taken = [], set()
    for item in data.get("concepts") or []:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        if not name:
            continue
        ids = []
        for index in item.get("questions") or []:
            # 없는 번호를 가리켰다 — 엉뚱한 질문에 개념을 붙이지 않는다.
            if not isinstance(index, int) or not 0 <= index < len(questions):
                continue
            question = questions[index]
            # 한 질문은 개념 하나에만. 겹쳐 세면 "몇 명이 막혔나"가 부푼다.
            if question.id in taken:
                continue
            taken.add(question.id)
            ids.append(question.id)
        if ids:
            grouped.append({"name": name, "question_ids": ids})

    untagged = [question.id for question in questions if question.id not in taken]
    return {"concepts": grouped, "untagged": untagged}
