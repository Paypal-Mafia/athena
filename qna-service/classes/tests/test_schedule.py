"""시간표 문자열에서 수업 회차의 시작·종료 시각을 읽는다.

"오늘 수업 회차"를 대화 한 덩어리로 묶으려면 이게 돼야 한다. 실제 시드
데이터 2,403건에 돌려 실패율 0%를 확인한 형태들을 그대로 시험한다.
"""
from datetime import datetime, time

from classes.services.schedule import parse_schedule, session_window


def dt(year, month, day, hour, minute=0):
    return datetime(year, month, day, hour, minute)


# ── 파싱 ────────────────────────────────────────────────────

def test_single_day():
    assert parse_schedule("화 18:00~19:00") == [(1, time(18, 0), time(19, 0))]


def test_multiple_days_share_one_time_range():
    """전체의 38.8%가 여러 요일이다."""
    assert parse_schedule("화 목 13:30~15:00") == [
        (1, time(13, 30), time(15, 0)),
        (3, time(13, 30), time(15, 0)),
    ]


def test_comma_separated_blocks():
    """블록마다 시간이 다른 강좌가 있다 — 쉼표를 안 다루면 20건이 통째로 실패한다."""
    assert parse_schedule("월 09:00~11:00, 화 목 09:00~10:30") == [
        (0, time(9, 0), time(11, 0)),
        (1, time(9, 0), time(10, 30)),
        (3, time(9, 0), time(10, 30)),
    ]


def test_same_day_can_appear_twice():
    """오전·오후로 나뉜 강좌가 있다."""
    assert parse_schedule("월 09:00~12:00, 월 13:30~15:30") == [
        (0, time(9, 0), time(12, 0)),
        (0, time(13, 30), time(15, 30)),
    ]


def test_blank_schedule_is_unknown():
    """시간표가 비어 있는 강좌가 128건 있다. 모른다고 답해야 한다."""
    assert parse_schedule("") is None
    assert parse_schedule(None) is None
    assert parse_schedule("   ") is None


def test_unreadable_schedule_is_unknown():
    assert parse_schedule("협의 후 결정") is None
    assert parse_schedule("화 18시부터") is None


def test_one_broken_block_fails_the_whole_string():
    """반만 아는 시간표로 수업 종료를 판단하면 엉뚱한 때 요약이 나간다."""
    assert parse_schedule("월 09:00~11:00, 협의") is None


# ── 회차 구간 ────────────────────────────────────────────────

SCHEDULE = "화 목 13:30~15:00"   # 2026-08-11은 화요일


def test_window_during_class():
    start, end = session_window(SCHEDULE, dt(2026, 8, 11, 14, 0))

    assert start == dt(2026, 8, 11, 13, 30)
    assert end == dt(2026, 8, 11, 15, 0)


def test_window_at_exact_start_is_inside():
    assert session_window(SCHEDULE, dt(2026, 8, 11, 13, 30)) is not None


def test_window_at_exact_end_is_outside():
    """종료 시각에 걸친 질문까지 수업 중으로 보면 요약 시점이 흐려진다."""
    assert session_window(SCHEDULE, dt(2026, 8, 11, 15, 0)) is None


def test_no_window_outside_class_hours():
    assert session_window(SCHEDULE, dt(2026, 8, 11, 22, 0)) is None


def test_no_window_on_a_day_without_class():
    """2026-08-12는 수요일 — 이 강좌는 화·목이다."""
    assert session_window(SCHEDULE, dt(2026, 8, 12, 14, 0)) is None


def test_picks_the_block_that_covers_the_moment():
    """오전·오후로 나뉜 강좌에서 지금 속한 쪽을 골라야 한다."""
    schedule = "월 09:00~12:00, 월 13:30~15:30"

    assert session_window(schedule, dt(2026, 8, 10, 10, 0)) == (
        dt(2026, 8, 10, 9, 0), dt(2026, 8, 10, 12, 0))
    assert session_window(schedule, dt(2026, 8, 10, 14, 0)) == (
        dt(2026, 8, 10, 13, 30), dt(2026, 8, 10, 15, 30))


def test_unknown_schedule_has_no_window():
    assert session_window("", dt(2026, 8, 11, 14, 0)) is None
