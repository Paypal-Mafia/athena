"""주차 리포트를 굽는다 — 교수님이 "학생들이 어디서 막혔나"를 보는 그 화면의 재료.

**새 일을 하지 않는다.** 개념 분류는 이미 `concepts.group_by_concept`가 한다. 여기가
하는 일은 그것을 부르고, 결과를 `WeekReport`에 붙잡아 두고, 그 위에 한 문단을 얹는
것뿐이다. 분류 로직을 여기에 다시 쓰면 커맨드(`manage.py concepts`)와 화면이 서로
다른 개념을 보여주게 된다.

## 무엇이 실패해도 집계는 남는다

층을 세 개로 나눈 이유다.

1. **질문**이 없으면 리포트가 없다(None). 빈 리포트는 "아무도 막히지 않았다"로
   읽히는데, 실제로는 그 주차가 아직 안 온 것이다.
2. **자료**가 없거나 **분류**가 실패하면 개념 없이 리포트를 만든다. 모든 질문이
   '개념 없음'으로 간다 — "어디서 막혔나"는 못 보여주지만 "무엇을 물었나"는
   그대로 보여준다. 분류 실패를 리포트 실패로 접으면 그것까지 잃는다.
3. **요약문**이 실패하면 빈 문자열이다. 한 문단 때문에 집계 전체가 사라지지 않는다.

`Verdict`가 확인/거부/확인 불가를 가르는 것과 같은 규율이다 — 실패의 종류가 다르면
결과도 달라야 한다.

## 자료는 누구 것이든 그 주차 것이면 된다

자료는 올린 사람에게 매여 있고(`ClassMaterial.owner`) 교수가 안 올렸을 수 있다.
여기서 자료를 읽는 목적은 **개념 이름을 자료의 용어로 뽑는 것**뿐이라 소유자를
가릴 이유가 없다. `manage.py concepts`가 이미 같은 판단을 하고 있다. 원본을 화면에
내보내지 않으므로 저작권 전제(원본 비공개)도 그대로다.
"""
import logging
import os

from django.db import transaction

from ..models import ClassMaterial, Question, WeekReport
from .concepts import group_by_concept

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-3.1-flash-lite"


def build_summary_prompt(offering, week, rows, total):
    """집계를 그대로 읽어 주는 한 문단을 청한다.

    **인원수를 프롬프트에 싣는다.** 없으면 모델이 "가장 많이 막힌 곳"을 지어낸다.
    질문 원문도 개념마다 몇 개만 싣는다 — 학생들이 무엇을 어떻게 오해했는지는
    개념 이름만으로는 안 보이고, 그게 교수가 다음 수업에서 쓸 정보다.
    """
    listed = []
    for row in rows:
        samples = " / ".join(question.archive_text
                            for question in row["questions"][:3])
        listed.append(f"- {row['name']}: {row['student_count']}명 "
                      f"({row['question_count']}건){f' · {samples}' if samples else ''}")
    body = "\n".join(listed) or "- (개념으로 묶이지 않았습니다)"

    return (
        f"'{offering.name}' 수업({offering.professor} 교수) {week}주차에 학생들이 "
        f"물은 질문 {total}건을 개념별로 묶은 결과입니다.\n\n"
        f"=== 집계 ===\n{body}\n=== 끝 ===\n\n"
        f"이 수업을 가르치는 교수님이 읽을 한 문단을 써주세요.\n"
        f"- **위 집계에 있는 것만** 쓰세요. 숫자를 바꾸거나 없는 개념을 만들지 마세요.\n"
        f"- 학생들이 무엇을 어떻게 오해한 것으로 보이는지 한 줄 적으세요. "
        f"질문에서 읽히지 않으면 적지 마세요.\n"
        f"- 3~4문장. 인사말·머리말 없이 본문만 쓰세요.\n"
        f"- 수업 방식을 평가하거나 훈수하지 마세요."
    )


def _call_model(prompt):
    """실제 LLM 호출. 테스트는 이 함수를 monkeypatch로 갈아끼운다."""
    from google import genai

    client = genai.Client(
        api_key=os.environ["GEMINI_API_KEY"],
        http_options={"timeout": 60_000},
    )
    response = client.models.generate_content(
        model=os.environ.get("QNA_MODEL", DEFAULT_MODEL),
        contents=prompt,
    )
    return response.text or ""


def narrate(offering, week, rows, total):
    """집계 위에 얹을 한 문단. 실패하면 빈 문자열 — 집계는 그대로 남는다."""
    if not os.environ.get("GEMINI_API_KEY"):
        logger.info("GEMINI_API_KEY가 없어 리포트 요약문을 만들지 않는다.")
        return ""
    try:
        return _call_model(build_summary_prompt(offering, week, rows, total)).strip()
    except Exception:
        logger.exception("리포트 요약문 생성 실패 — 집계는 그대로 둔다.")
        return ""


def build(offering, week, *, classify=None, narrate=narrate):
    """이 강좌 이 주차의 리포트를 굽고 저장한다. 질문이 없으면 None.

    이미 있으면 갈아끼운다 — 분류가 나아지면 다시 구울 수 있어야 한다.
    """
    classify = classify or group_by_concept
    questions = list(Question.objects
                     .filter(class_offering=offering, week=week, archived=True)
                     .order_by("created_at", "id"))
    if not questions:
        return None

    grouped = None
    material = (ClassMaterial.objects
                .filter(class_offering=offering, week=week).first())
    if material:
        grouped = classify(offering, week, material.layout_map(), questions)
    else:
        logger.info("%s %s주차 자료가 없어 개념 분류를 건너뛴다.", offering, week)

    if grouped is None:
        # 개념 이름을 못 뽑았다. 질문은 그대로 보여준다.
        grouped = {"concepts": [], "untagged": [question.id for question in questions]}

    with transaction.atomic():
        report, _ = WeekReport.objects.update_or_create(
            class_offering=offering, week=week,
            defaults={"concepts": grouped["concepts"], "untagged": grouped["untagged"],
                      "summary": ""},
        )

    # 요약문은 화면이 보여줄 순서를 그대로 읽어야 한다 — 순위를 여기서 다시 매기면
    # "가장 많이 막힌 곳"이 화면과 어긋난다.
    text = narrate(offering, week, report.concept_rows(), len(questions))
    if text:
        report.summary = text
        report.save(update_fields=["summary", "built_at"])
    return report
