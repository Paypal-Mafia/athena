"""학기 주차 계산.

주차 상한·하한을 여기(classes)에 두고 qna가 읽어간다. 앱 의존은
qna → classes 한 방향으로만 흐르므로 반대로 두면 순환한다.
"""
from datetime import date

from django.conf import settings

MIN_WEEK = 1
MAX_WEEK = 16


def current_week(today=None):
    """CURRENT_SEMESTER의 개강일로부터 오늘이 몇 주차인지. 1~16으로 자른다.

    자동 계산은 어디까지나 입력 폼의 초기값이다. 휴강·보강으로 실제 진도와
    어긋날 수 있으므로 학생이 고칠 수 있어야 한다.
    """
    start = settings.SEMESTER_START.get(settings.CURRENT_SEMESTER)
    if start is None:
        return MIN_WEEK
    if today is None:
        today = date.today()
    week = (today - start).days // 7 + 1
    return max(MIN_WEEK, min(MAX_WEEK, week))
