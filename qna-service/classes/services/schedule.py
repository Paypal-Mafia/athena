"""시간표 문자열에서 수업 회차의 시작·종료 시각을 읽는다.

`ClassOffering.schedule`은 공식 시간표 엑셀의 원본 문자열이라 형태가 정해져
있지 않을까 걱정했는데, 시드 데이터 2,403건에 돌려 보니 두 가지로 다 덮인다.

    "화 18:00~19:00"                    한 블록
    "화 목 13:30~15:00"                  요일 여럿이 같은 시간대를 공유 (38.8%)
    "월 09:00~11:00, 화 목 09:00~10:30"   쉼표로 나뉜 여러 블록 (20건)

쉼표까지 다루면 실패율이 0%가 된다. 다만 시간표가 아예 비어 있는 강좌가
128건(5%) 있어, 그 강좌는 수업 회차를 알 수 없다 — None으로 답하고 호출부가
다른 방법으로 세션을 끊게 한다.
"""
import re
from datetime import datetime

DAYS = "월화수목금토일"

# "화 목 13:30~15:00" — 요일 하나 이상 + 시작~종료 한 쌍
_BLOCK = re.compile(
    r"^(?P<days>[월화수목금토일](?:\s+[월화수목금토일])*)\s+"
    r"(?P<start>\d{1,2}:\d{2})\s*~\s*(?P<end>\d{1,2}:\d{2})$"
)


def _to_time(text):
    hour, minute = text.split(":")
    return datetime.strptime(f"{int(hour):02d}:{minute}", "%H:%M").time()


def parse_schedule(text):
    """[(요일 인덱스, 시작 시각, 종료 시각)] 또는 None.

    한 블록이라도 읽지 못하면 통째로 None을 준다. 반만 아는 시간표로 수업
    종료를 판단하면 엉뚱한 때 요약이 나가기 때문이다.
    """
    blocks = [block.strip() for block in (text or "").split(",") if block.strip()]
    if not blocks:
        return None

    slots = []
    for block in blocks:
        match = _BLOCK.match(block)
        if not match:
            return None
        start, end = _to_time(match["start"]), _to_time(match["end"])
        slots.extend((DAYS.index(day), start, end) for day in match["days"].split())
    return slots


def session_window(text, when):
    """`when`이 속한 수업 회차의 (시작, 종료) datetime. 수업 시간이 아니면 None.

    시작 시각은 회차 안으로, 종료 시각은 밖으로 본다 — 종료에 걸친 질문까지
    수업 중으로 치면 요약을 내보낼 시점이 흐려진다.
    """
    slots = parse_schedule(text)
    if not slots:
        return None

    for weekday, start, end in slots:
        if weekday != when.weekday():
            continue
        if start <= when.time() < end:
            return (
                datetime.combine(when.date(), start),
                datetime.combine(when.date(), end),
            )
    return None
