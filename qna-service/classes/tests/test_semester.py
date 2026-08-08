from datetime import date

import pytest

from classes.services.semester import MAX_WEEK, MIN_WEEK, current_week


def test_first_day_of_semester_is_week_1():
    assert current_week(today=date(2026, 9, 1)) == 1


def test_six_days_in_is_still_week_1():
    assert current_week(today=date(2026, 9, 7)) == 1


def test_two_weeks_in_is_week_3():
    assert current_week(today=date(2026, 9, 15)) == 3


def test_before_semester_starts_clamps_to_first_week():
    assert current_week(today=date(2026, 8, 1)) == MIN_WEEK


def test_long_after_semester_clamps_to_last_week():
    assert current_week(today=date(2027, 3, 1)) == MAX_WEEK


def test_unknown_semester_falls_back_to_first_week(settings):
    settings.SEMESTER_START = {}

    assert current_week(today=date(2026, 9, 15)) == MIN_WEEK


@pytest.mark.django_db
def test_current_semester_endpoint(auth_client):
    response = auth_client.get("/api/semester/current")

    assert response.status_code == 200
    body = response.json()
    assert body["year"] == 2026
    assert body["semester"] == "2학기"
    assert MIN_WEEK <= body["week"] <= MAX_WEEK
