"""대화 세션 — 한 사람이 한 수업에서 한 회차 동안 이어간 대화.

PRD: 대화 단위는 "오늘 수업 회차"다. 수업 시간 밖 질문은 별도 세션으로 묶는다.
"""
from datetime import datetime

import pytest
from django.utils import timezone

from qna.models import Conversation


def at(year, month, day, hour, minute=0):
    """서울 시각 기준 aware datetime."""
    return timezone.make_aware(datetime(year, month, day, hour, minute))


@pytest.fixture
def tue_class(offering):
    """2026-08-11은 화요일."""
    offering.schedule = "화 목 13:30~15:00"
    offering.save(update_fields=["schedule"])
    return offering


@pytest.mark.django_db
def test_questions_in_the_same_class_meeting_share_one_conversation(user, tue_class):
    first = Conversation.for_moment(user, tue_class, week=5, when=at(2026, 8, 11, 13, 40))
    second = Conversation.for_moment(user, tue_class, week=5, when=at(2026, 8, 11, 14, 50))

    assert first.pk == second.pk


@pytest.mark.django_db
def test_conversation_knows_when_the_class_ends(user, tue_class):
    conversation = Conversation.for_moment(user, tue_class, week=5, when=at(2026, 8, 11, 14, 0))

    assert timezone.localtime(conversation.started_at).hour == 13
    assert timezone.localtime(conversation.ends_at).hour == 15


@pytest.mark.django_db
def test_a_question_outside_class_hours_starts_its_own_conversation(user, tue_class):
    """복습·시험 전날 질문을 수업 중 대화에 섞으면 요약이 뒤죽박죽이 된다."""
    during = Conversation.for_moment(user, tue_class, week=5, when=at(2026, 8, 11, 14, 0))
    evening = Conversation.for_moment(user, tue_class, week=5, when=at(2026, 8, 11, 22, 0))

    assert during.pk != evening.pk
    assert evening.ends_at is None      # 언제 끝나는지 알 수 없다


@pytest.mark.django_db
def test_next_class_meeting_is_a_new_conversation(user, tue_class):
    """2026-08-13은 목요일 — 같은 강좌의 다음 회차."""
    tuesday = Conversation.for_moment(user, tue_class, week=5, when=at(2026, 8, 11, 14, 0))
    thursday = Conversation.for_moment(user, tue_class, week=5, when=at(2026, 8, 13, 14, 0))

    assert tuesday.pk != thursday.pk


@pytest.mark.django_db
def test_a_class_meeting_twice_a_day_gets_two_conversations(user, offering):
    offering.schedule = "월 09:00~12:00, 월 13:30~15:30"
    offering.save(update_fields=["schedule"])

    morning = Conversation.for_moment(user, offering, week=5, when=at(2026, 8, 10, 10, 0))
    afternoon = Conversation.for_moment(user, offering, week=5, when=at(2026, 8, 10, 14, 0))

    assert morning.pk != afternoon.pk


@pytest.mark.django_db
def test_changing_week_starts_a_new_conversation(user, tue_class):
    """주차가 바뀌면 근거 자료가 바뀐다. 맥락을 이어받으면 엉뚱한 답이 된다."""
    week5 = Conversation.for_moment(user, tue_class, week=5, when=at(2026, 8, 11, 14, 0))
    week6 = Conversation.for_moment(user, tue_class, week=6, when=at(2026, 8, 11, 14, 10))

    assert week5.pk != week6.pk


@pytest.mark.django_db
def test_class_without_a_schedule_falls_back_to_daily_conversations(user, offering):
    """시간표가 비어 있는 강좌가 128건 있다. 그래도 대화는 묶여야 한다."""
    offering.schedule = ""
    offering.save(update_fields=["schedule"])

    morning = Conversation.for_moment(user, offering, week=5, when=at(2026, 8, 10, 9, 0))
    evening = Conversation.for_moment(user, offering, week=5, when=at(2026, 8, 10, 21, 0))
    next_day = Conversation.for_moment(user, offering, week=5, when=at(2026, 8, 11, 9, 0))

    assert morning.pk == evening.pk     # 같은 날은 한 대화
    assert morning.pk != next_day.pk
    assert morning.ends_at is None


@pytest.mark.django_db
def test_two_students_never_share_a_conversation(user, other_user, tue_class):
    mine = Conversation.for_moment(user, tue_class, week=5, when=at(2026, 8, 11, 14, 0))
    theirs = Conversation.for_moment(other_user, tue_class, week=5, when=at(2026, 8, 11, 14, 0))

    assert mine.pk != theirs.pk


@pytest.mark.django_db
def test_conversation_is_over_only_after_the_class_ends(user, tue_class):
    conversation = Conversation.for_moment(user, tue_class, week=5, when=at(2026, 8, 11, 14, 0))

    assert conversation.is_over(at(2026, 8, 11, 14, 59)) is False
    assert conversation.is_over(at(2026, 8, 11, 15, 0)) is True


@pytest.mark.django_db
def test_a_conversation_without_an_end_time_is_over_the_next_day(user, offering):
    """수업 밖 대화는 끝나는 시각을 모른다 — 날이 바뀌면 닫힌 것으로 본다."""
    offering.schedule = ""
    offering.save(update_fields=["schedule"])
    conversation = Conversation.for_moment(user, offering, week=5, when=at(2026, 8, 10, 21, 0))

    assert conversation.is_over(at(2026, 8, 10, 23, 30)) is False
    assert conversation.is_over(at(2026, 8, 11, 0, 10)) is True
