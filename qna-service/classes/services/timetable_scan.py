"""에브리타임 시간표 캡처에서 읽어낸 과목을 공식 카탈로그에 붙인다.

왜 캡처인가: 세종대에는 개인 수강내역을 내려주는 공개 API가 없다.
`iml1111/sejong-univ-auth`도 이름·학과·학년·재학상태까지고 시간표는 주지 않는다
(2026-08-11 확인). 그래서 학생이 자기 화면을 스스로 캡처해 올리는 길만 남는다.

## 이 모듈이 지키는 두 가지

**1. 이름만으로는 절대 붙이지 않는다.**
2026-2학기 카탈로그 2,531행을 실제로 세어 보면 교과목명만으로 한 행까지 좁혀지는
비율이 33.3%다. `졸업연구및진로2`가 378행, `대학영어`가 64행이다. 이름만 보고
붙이면 셋 중 둘이 틀린다. 틀리게 붙으면 그 학생의 질문·답변·자료가 통째로 엉뚱한
강좌에 매달리고, `Enrollment`를 지워도 그 아래 쌓인 것들은 따라 지워지지 않는다.

**2. 시간표가 스스로를 검증한다 (왕복 확인).**
캡처는 시간표라서 요일·시간이 반드시 찍혀 있다. 붙이려는 강좌의
`ClassOffering.schedule`을 `parse_schedule`로 되읽어, 캡처에서 읽은 요일·시간이
그 안에 들어 있는지 본다. 정답지도 모델 심판도 필요 없는 결정적 검증이고,
근거 인용문을 원문에서 되찾는 `locate_evidence`와 성격이 같다.

왕복이 어긋나거나 후보가 둘 이상이면 **자동으로 등록하지 않는다.** 후보를 돌려주고
사람이 고른다. 억지 폴백은 틀린 답을 그럴듯하게 내놓아 더 해롭다는 이 프로젝트의
규율이 여기에도 그대로 적용된다.

## 저장하지 않는 것

캡처 이미지는 요청 메모리에서만 다루고 어디에도 저장하지 않는다. 시간표는 "이 사람이
어느 요일 몇 시에 어느 건물에 있는지"를 알려주는 개인정보이고, 우리가 원하는 것은
`Enrollment` 몇 줄뿐이다. 저장하지 않으면 파기 의무도 유출 위험도 마이그레이션도
생기지 않는다.
"""
from dataclasses import dataclass, field

from classes.services.schedule import DAYS, parse_schedule


class ScanError(ValueError):
    """캡처에서 읽은 내용이 시간표로 성립하지 않는다."""


@dataclass(frozen=True)
class Slot:
    """요일 하나와 시작·종료 시각. schedule.parse_schedule의 원소와 같은 모양."""

    day: int          # 0=월 … 6=일
    start: str        # "13:00"
    end: str          # "15:00"


@dataclass
class ScannedCourse:
    """캡처에서 읽어낸 과목 하나. 카탈로그와 대조하기 전의 날것."""

    name: str
    professor: str = ""
    room: str = ""
    slots: list = field(default_factory=list)


def _clean(text):
    """비교용으로만 쓰는 정규화. 공백·괄호 안 분반 표기를 지운다.

    화면 표기는 사람이 읽기 좋게 띄어져 있고 카탈로그는 붙어 있는 경우가 흔하다
    ("알고리즘 및 실습" vs "알고리즘및실습"). 저장하는 값은 건드리지 않는다.
    """
    return "".join((text or "").split())


def _to_slots(raw_slots):
    slots = []
    for raw in raw_slots or []:
        day = raw.get("day")
        if isinstance(day, str):
            day = DAYS.index(day) if day in DAYS else None
        if day is None or not (0 <= day < len(DAYS)):
            raise ScanError(f"요일을 읽을 수 없습니다: {raw.get('day')!r}")
        start, end = raw.get("start"), raw.get("end")
        if not _looks_like_time(start) or not _looks_like_time(end):
            raise ScanError(f"시각을 읽을 수 없습니다: {start!r}~{end!r}")
        slots.append(Slot(day=day, start=_pad(start), end=_pad(end)))
    return slots


def _looks_like_time(text):
    if not isinstance(text, str) or ":" not in text:
        return False
    hour, _, minute = text.partition(":")
    return hour.isdigit() and minute.isdigit() and 0 <= int(hour) <= 23 and 0 <= int(minute) < 60


def _pad(text):
    hour, _, minute = text.partition(":")
    return f"{int(hour):02d}:{minute}"


def parse_courses(payload):
    """모델이 돌려준 JSON → [ScannedCourse].

    형태가 조금이라도 어긋나면 크게 터뜨린다. 반쯤 읽은 시간표로 수강 과목을
    제안하면, 무엇이 빠졌는지 아무도 모르는 채 목록이 그럴듯해 보인다.
    """
    if isinstance(payload, dict):
        payload = payload.get("courses")
    if not isinstance(payload, list):
        raise ScanError("과목 목록을 찾을 수 없습니다.")

    courses = []
    for raw in payload:
        if not isinstance(raw, dict):
            raise ScanError("과목 항목이 객체가 아닙니다.")
        name = (raw.get("name") or "").strip()
        if not name:
            raise ScanError("과목명이 비어 있습니다.")
        courses.append(ScannedCourse(
            name=name,
            professor=(raw.get("professor") or "").strip(),
            room=(raw.get("room") or "").strip(),
            slots=_to_slots(raw.get("slots")),
        ))
    return courses


def schedule_agrees(scanned, offering):
    """캡처에서 읽은 요일·시간이 강좌 시간표 안에 전부 들어 있는가 (왕복 확인).

    캡처에 시간이 없거나 강좌 시간표가 비어 있으면(카탈로그 2,531행 중 128행)
    확인할 수 없으므로 None을 준다. False(어긋남)와 구별해야 한다 — 확인 못 한
    것을 어긋난 것으로 세면 멀쩡한 강좌가 후보에서 빠진다.
    """
    if not scanned.slots:
        return None
    catalog = parse_schedule(offering.schedule)
    if not catalog:
        return None

    known = {(day, start.strftime("%H:%M"), end.strftime("%H:%M")) for day, start, end in catalog}
    return all((slot.day, slot.start, slot.end) in known for slot in scanned.slots)


def rank_candidates(scanned, offerings):
    """[(강좌, 왜 남았는지)] — 좁혀진 순서대로.

    이름 → 교수 → 시간표 → 강의실 순으로 좁힌다. 어떤 단계에서 후보가 0이 되면
    그 단계는 적용하지 않는다. 캡처에 교수명 대신 강의실이 찍히는 설정이 있고,
    화면에 적힌 교수명이 카탈로그의 '메인교수명'과 다를 수 있기 때문이다.
    """
    name = _clean(scanned.name)
    matched = [o for o in offerings if _clean(o.name) == name]
    reasons = ["과목명"]

    def narrow(pool, keep, label):
        kept = [o for o in pool if keep(o)]
        if kept and len(kept) < len(pool):
            reasons.append(label)
            return kept
        return kept or pool

    if scanned.professor:
        matched = narrow(matched, lambda o: _clean(o.professor) == _clean(scanned.professor), "교수명")
    if scanned.slots:
        matched = narrow(matched, lambda o: schedule_agrees(scanned, o) is True, "시간표")
    if scanned.room:
        matched = narrow(matched, lambda o: _clean(o.room) == _clean(scanned.room), "강의실")

    return [(offering, list(reasons)) for offering in matched]


def propose(scanned, offerings):
    """한 과목에 대한 제안. 화면과 API가 그대로 쓰는 모양.

    `auto`가 True인 것만 자동 등록 대상이다. 후보가 정확히 하나로 좁혀진 뒤,
    둘 중 하나여야 한다.

    - 시간표 왕복 확인을 **통과했다** (어긋남도, 확인 불가도 아니다), 또는
    - **카탈로그에 시간이 아예 없는 강좌다.** K-MOOC 같은 온라인 과목은 시간표가
      빈 문자열이라(2,531행 중 128행) 왕복 확인이 원천적으로 불가능하다. 이걸
      '확인 실패'로 세면 그 128행은 영원히 자동 등록될 수 없다 — 확인할 방법이
      없는 것과 확인해 봤더니 틀린 것은 다르다.

    두 번째 조항이 33.3% 함정을 다시 열지 않는 이유는 **후보 1개라는 조건이 앞에
    있기 때문**이다. 시간표 없는 128행 중 이름이 카탈로그 전체에서 유일한 것은
    64행뿐이고, 나머지 64행(`인공지능과빅데이터` 16행, `졸업작품` 5행 …)은 애초에
    후보가 여럿이라 여기까지 오지 못한다. 위험 구간이 스스로 닫힌다.

    'K-MOOC'이라는 이름으로 예외를 두지 않은 이유도 같다 — `K-MOOC:웨어러블컴퓨터디자인`은
    3행이라 이름으로 예외를 박으면 그대로 뚫린다. 기준은 이름이 아니라 **시간의 부재**다.

    이름만으로 하나가 남았다고 자동이 되지는 않는다(시간표가 있는 강좌라면). 동명 강좌가
    우연히 하나뿐일 수도 있지만, 그 판단을 시간표 확인 없이 내리면 33.3%로 되돌아간다.
    """
    ranked = rank_candidates(scanned, offerings)
    only = ranked[0][0] if len(ranked) == 1 else None
    checked = schedule_agrees(scanned, only) if only is not None else None
    unverifiable = only is not None and not parse_schedule(only.schedule)
    return {
        "scanned": scanned,
        "candidates": [offering for offering, _ in ranked],
        "matched_by": ranked[0][1] if ranked else [],
        # 화면이 "무엇으로 확인했는가"를 사람에게 보여줄 수 있도록 3상태를 그대로 내보낸다.
        # True 시간표로 확인 / False 어긋남 / None 확인할 방법이 없었음.
        "schedule_checked": checked,
        "auto": bool(checked is True or (checked is None and unverifiable)),
    }


# ── 캡처 읽기 (모델과 닿는 유일한 지점) ─────────────────────

SCAN_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "courses": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "name": {"type": "STRING", "description": "칸에 적힌 과목명 그대로"},
                    "professor": {"type": "STRING", "description": "적혀 있으면 교수명, 없으면 빈 문자열"},
                    "room": {"type": "STRING", "description": "적혀 있으면 강의실, 없으면 빈 문자열"},
                    "slots": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {
                                "day": {"type": "STRING", "description": "월 화 수 목 금 토 일 중 하나"},
                                "start": {"type": "STRING", "description": "HH:MM"},
                                "end": {"type": "STRING", "description": "HH:MM"},
                            },
                            "required": ["day", "start", "end"],
                        },
                    },
                },
                "required": ["name", "professor", "room", "slots"],
            },
        },
    },
    "required": ["courses"],
}

# 지어내지 말라고 못 박는다. 시간표 칸에 적힌 것만 옮기면 되는 일이고, 모르는 칸을
# 그럴듯하게 채우면 그 과목이 엉뚱한 강좌에 붙는다 — 되돌리기 비싼 실패다.
SCAN_PROMPT = (
    "이 이미지는 대학생의 주간 시간표 화면 캡처입니다. 칸에 적힌 내용을 그대로 옮기세요.\n"
    "\n"
    "규칙:\n"
    "- 화면에 적혀 있지 않은 것은 절대 채우지 마세요. 교수명이나 강의실이 안 보이면 빈 문자열로 둡니다.\n"
    "- 과목명은 줄바꿈·말줄임 없이 칸에 보이는 글자 그대로 옮깁니다. 아는 과목이라도 정식 명칭으로 고치지 마세요.\n"
    "- 한 과목이 여러 요일에 걸쳐 있으면 요일마다 slots 항목을 따로 만듭니다.\n"
    "- 시각은 칸의 위아래 경계가 가리키는 시각을 24시간 HH:MM 으로 적습니다.\n"
    "- 시간표가 아닌 이미지면 courses 를 빈 목록으로 두세요."
)


def _call_vision(image_bytes, mime_type, model):
    """모델 호출. 테스트는 이 함수를 갈아끼운다 — 캡처 한 장에 무료 티어를 쓰지 않는다."""
    import os

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"],
                          http_options={"timeout": 60_000})
    response = client.models.generate_content(
        model=model,
        contents=[types.Part(text=SCAN_PROMPT),
                  types.Part.from_bytes(data=image_bytes, mime_type=mime_type)],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=SCAN_SCHEMA,
        ),
    )
    return response.text or ""


def read_capture(image_bytes, mime_type, model=None):
    """캡처 이미지 → [ScannedCourse].

    D-13은 답변 경로에 멀티모달을 안 쓰기로 했는데, 그 근거는 지연이 4.2배
    (2.2초 → 9.1초)라는 것이었다. 여기는 한 학기에 한 번 하는 등록 작업이라
    9초가 아무 문제가 되지 않는다. 같은 실측이 정반대 결론을 준다.
    """
    import json
    import os

    model = model or os.environ.get("QNA_SCAN_MODEL") or os.environ.get("QNA_MODEL", "gemini-3.1-flash-lite")
    raw = _call_vision(image_bytes, mime_type, model)
    try:
        payload = json.loads(raw)
    except (TypeError, ValueError) as exc:
        raise ScanError("시간표를 읽지 못했습니다.") from exc
    return parse_courses(payload)
