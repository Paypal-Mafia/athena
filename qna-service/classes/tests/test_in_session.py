"""지금 수업 중인지 — 홈에서 어느 진입을 앞세울지가 여기에 걸린다."""
from datetime import datetime

import pytest
from classes import serializers as class_serializers
from classes.models import ClassOffering, Enrollment
from django.utils import timezone


def _at(monkeypatch, text):
    """'2026-08-11 18:30' 같은 지역시각으로 지금을 고정한다."""
    fixed = timezone.make_aware(datetime.strptime(text, "%Y-%m-%d %H:%M"))
    monkeypatch.setattr(class_serializers, "_now", lambda: fixed)


@pytest.mark.django_db
def test_in_session_is_true_during_the_class(auth_client, offering, enrollment,
                                             monkeypatch):
    """offering 픽스처는 '화 18:00~19:00'이고 2026-08-11은 화요일이다."""
    _at(monkeypatch, "2026-08-11 18:30")

    rows = auth_client.get("/api/classes/mine").json()

    assert rows[0]["in_session"] is True


@pytest.mark.django_db
def test_in_session_is_false_after_the_class_ends(auth_client, offering, enrollment,
                                                  monkeypatch):
    """종료 시각은 회차 밖으로 본다 — 끝난 수업을 수업 중이라 하지 않는다."""
    _at(monkeypatch, "2026-08-11 19:00")

    rows = auth_client.get("/api/classes/mine").json()

    assert rows[0]["in_session"] is False


@pytest.mark.django_db
def test_in_session_is_false_on_another_day(auth_client, offering, enrollment,
                                            monkeypatch):
    _at(monkeypatch, "2026-08-12 18:30")   # 수요일

    rows = auth_client.get("/api/classes/mine").json()

    assert rows[0]["in_session"] is False


@pytest.mark.django_db
def test_a_class_without_a_timetable_is_never_in_session(auth_client, user, monkeypatch):
    """시간표가 빈 강좌가 5%(128건) 있다. 모르는 것을 참이라 하지 않는다."""
    blank = ClassOffering.objects.create(
        year=2026, semester="2학기", course_code="099999", section="001",
        dept="컴퓨터공학과", name="시간표없는수업", professor="교수", schedule="",
    )
    Enrollment.objects.create(user=user, class_offering=blank)
    _at(monkeypatch, "2026-08-11 18:30")

    rows = auth_client.get("/api/classes/mine").json()

    assert all(row["in_session"] is False for row in rows)
