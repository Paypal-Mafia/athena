import pytest

from classes.models import ClassOffering
from qna.models import Question


@pytest.fixture
def last_year_offering(db, offering):
    """같은 과목의 작년 개설분 (학수번호·학과 동일, 연도·분반·교수 다름)."""
    return ClassOffering.objects.create(
        year=2025, semester="2학기", course_code=offering.course_code,
        section="003", dept=offering.dept, name=offering.name,
        professor="지난학기교수",
    )


@pytest.fixture
def last_year_questions(db, last_year_offering, other_user):
    return {
        3: Question.objects.create(class_offering=last_year_offering, author=other_user,
                                   week=3, content="3주차 질문"),
        7: Question.objects.create(class_offering=last_year_offering, author=other_user,
                                   week=7, content="7주차 질문"),
    }


@pytest.mark.django_db
def test_related_offerings_lists_other_semesters(auth_client, offering, enrollment,
                                                 last_year_offering):
    response = auth_client.get(f"/api/classes/{offering.id}/related-offerings")

    assert response.status_code == 200
    assert [row["id"] for row in response.json()] == [last_year_offering.id]


@pytest.mark.django_db
def test_related_questions_returns_past_semester_questions(
    auth_client, offering, enrollment, last_year_offering, last_year_questions
):
    """지난 학기를 직접 수강하지 않았어도, 지금 그 과목을 들으면 읽을 수 있다."""
    response = auth_client.get(f"/api/classes/{last_year_offering.id}/related-questions")

    assert response.status_code == 200
    assert response.json()["count"] == 2


@pytest.mark.django_db
def test_related_questions_filters_by_week(
    auth_client, offering, enrollment, last_year_offering, last_year_questions
):
    response = auth_client.get(
        f"/api/classes/{last_year_offering.id}/related-questions", {"week": 3}
    )

    results = response.json()["results"]
    assert [row["id"] for row in results] == [last_year_questions[3].id]


@pytest.mark.django_db
def test_related_questions_denied_without_lineage_enrollment(
    auth_client, last_year_offering, last_year_questions
):
    """계보 어느 학기에도 등록이 없으면 못 본다."""
    response = auth_client.get(f"/api/classes/{last_year_offering.id}/related-questions")

    assert response.status_code == 403


@pytest.mark.django_db
def test_related_questions_ignores_other_dept_with_same_course_code(
    auth_client, offering, enrollment, other_user
):
    """학수번호가 같아도 학과가 다르면 다른 과목이다."""
    other_dept = ClassOffering.objects.create(
        year=2025, semester="2학기", course_code=offering.course_code,
        section="001", dept="건축학과", name=offering.name,
    )
    Question.objects.create(class_offering=other_dept, author=other_user,
                            week=3, content="건축과 질문")

    response = auth_client.get(f"/api/classes/{other_dept.id}/related-questions")

    assert response.status_code == 403


@pytest.mark.django_db
@pytest.mark.parametrize("bad_week", ["abc", "²", "0", "17"])
def test_related_questions_rejects_invalid_week(
    auth_client, offering, enrollment, last_year_offering, last_year_questions, bad_week
):
    response = auth_client.get(
        f"/api/classes/{last_year_offering.id}/related-questions", {"week": bad_week}
    )

    assert response.status_code == 400


@pytest.mark.django_db
def test_question_detail_readable_via_lineage(
    auth_client, offering, enrollment, last_year_offering, last_year_questions
):
    """지난 학기 질문 목록이 준 ID는 상세로도 열린다 (직접 수강 불필요)."""
    question_id = last_year_questions[3].id

    response = auth_client.get(f"/api/questions/{question_id}")

    assert response.status_code == 200
    assert response.json()["week"] == 3
