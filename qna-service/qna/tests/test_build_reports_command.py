"""`manage.py build_reports` — 시연 전에 리포트를 미리 구워 둔다.

조회할 때 만드는 경로만 있으면 발표장에서 교수 화면을 처음 여는 그 순간에 모델
호출을 기다린다. 미리 구워 두면 그 대기가 사라지고, 모델이 그날 흔들려도 화면은
이미 만들어진 것을 읽는다.
"""
import pytest
from django.core.management import CommandError, call_command
from qna.models import Question, WeekReport


def make_question(offering, author, week, content, archived=True):
    return Question.objects.create(
        class_offering=offering, author=author, week=week,
        content=content, archived=archived,
    )


def test_every_week_with_questions_gets_a_report(offering, user):
    make_question(offering, user, 3, "3주차 질문")
    make_question(offering, user, 5, "5주차 질문")

    call_command("build_reports", class_id=offering.id)

    built = set(WeekReport.objects.values_list("week", flat=True))
    assert built == {3, 5}


def test_a_single_week_can_be_targeted(offering, user):
    make_question(offering, user, 3, "3주차 질문")
    make_question(offering, user, 5, "5주차 질문")

    call_command("build_reports", class_id=offering.id, week=3)

    assert list(WeekReport.objects.values_list("week", flat=True)) == [3]


def test_weeks_nobody_asked_about_are_skipped(offering, user):
    make_question(offering, user, 3, "3주차 질문")
    make_question(offering, user, 6, "내려간 질문", archived=False)

    call_command("build_reports", class_id=offering.id)

    assert list(WeekReport.objects.values_list("week", flat=True)) == [3]


def test_rebuilding_replaces_the_stale_one(offering, user):
    """프리워밍은 갱신이 목적이다 — 이미 있는 것도 다시 굽는다."""
    make_question(offering, user, 3, "3주차 질문")
    WeekReport.objects.create(class_offering=offering, week=3, summary="낡은 요약",
                              concepts=[{"name": "낡은 개념", "question_ids": []}])

    call_command("build_reports", class_id=offering.id)

    report = WeekReport.objects.get(class_offering=offering, week=3)
    assert report.concepts == []
    assert report.summary == ""


def test_a_class_with_no_questions_is_an_error_not_a_silent_success(offering):
    """빈 강좌에 조용히 성공하면 시연 전에 "구웠다"고 믿게 된다."""
    with pytest.raises(CommandError):
        call_command("build_reports", class_id=offering.id)


def test_an_unknown_class_is_an_error(db):
    with pytest.raises(CommandError):
        call_command("build_reports", class_id=999999)
