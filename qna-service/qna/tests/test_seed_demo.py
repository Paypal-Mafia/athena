"""데모용 지난 학기 문답 시드.

"선배들이 이 주차에 많이 한 질문"은 지난 학기 기록이 있어야 보인다. 새 서비스는
그 기록이 비어 있어 차별점이 화면에 드러나지 않는다 — 시드로 채운다.
"""
import pytest
from django.core.management import call_command

from classes.models import ClassOffering
from qna.models import Question


@pytest.mark.django_db
def test_seed_creates_a_past_semester_in_the_same_lineage(offering):
    call_command("seed_demo", class_id=offering.id, week=5)

    past = ClassOffering.objects.exclude(id=offering.id).get()
    assert past.course_code == offering.course_code
    assert past.dept == offering.dept          # 계보가 같아야 지난 학기로 잡힌다
    assert (past.year, past.semester) < (offering.year, offering.semester)


@pytest.mark.django_db
def test_seed_fills_the_requested_week_with_answered_questions(offering):
    call_command("seed_demo", class_id=offering.id, week=5)

    questions = Question.objects.exclude(class_offering=offering)
    assert questions.count() >= 5
    assert {q.week for q in questions} == {5}
    assert all(hasattr(q, "answer") for q in questions)


@pytest.mark.django_db
def test_seeding_twice_does_not_pile_up(offering):
    """데모 준비 중 여러 번 돌리게 된다. 질문이 두 배로 늘면 안 된다."""
    call_command("seed_demo", class_id=offering.id, week=5)
    before = Question.objects.count()

    call_command("seed_demo", class_id=offering.id, week=5)

    assert Question.objects.count() == before


@pytest.mark.django_db
def test_seeded_questions_are_not_authored_by_a_real_student(offering, user):
    """시드는 눈에 보이는 데이터다. 실제 사용자 이름이 붙으면 안 된다."""
    call_command("seed_demo", class_id=offering.id, week=5)

    authors = {q.author for q in Question.objects.exclude(class_offering=offering)}
    assert user not in authors
