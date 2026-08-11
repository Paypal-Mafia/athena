"""교수용 주차 리포트 API.

두 가지를 지킨다.

- **문**: 이 강좌의 교수만 열린다. 수강생도, 다른 강좌 교수도 못 연다.
- **익명**: 질문은 문자열로만 내려간다. 응답에 작성자를 담을 자리가 아예 없다.
  이름이 보인다는 걸 알면 학생이 솔직하게 못 묻고, 그러면 이 리포트의 재료 자체가
  마른다. 필드를 안 넣는 게 아니라 **넣을 자리를 만들지 않는** 쪽을 택했다.
"""
import pytest
from qna.models import Question, WeekReport
from rest_framework.test import APIClient


@pytest.fixture
def prof_client(professor):
    client = APIClient()
    client.force_authenticate(user=professor)
    return client


def make_question(offering, author, week, content, archived=True, archived_content=""):
    return Question.objects.create(
        class_offering=offering, author=author, week=week, content=content,
        archived=archived, archived_content=archived_content,
    )


def detail_url(offering, week):
    return f"/api/classes/{offering.id}/week-reports/{week}"


def list_url(offering):
    return f"/api/classes/{offering.id}/week-reports"


def test_professor_reads_the_concepts_and_how_many_got_stuck(
        prof_client, offering, user, other_user):
    mine = make_question(offering, user, 3, "부모가 자식보다 작아도 되나요?")
    theirs = make_question(offering, other_user, 3, "형제끼리는 왜 비교 안 하나요?")
    WeekReport.objects.create(
        class_offering=offering, week=3, summary="힙 순서 속성에서 많이 막혔습니다.",
        concepts=[{"name": "힙 순서 속성", "question_ids": [mine.id, theirs.id]}],
    )

    response = prof_client.get(detail_url(offering, 3))

    assert response.status_code == 200
    assert response.data["summary"] == "힙 순서 속성에서 많이 막혔습니다."
    (concept,) = response.data["concepts"]
    assert concept["name"] == "힙 순서 속성"
    assert concept["student_count"] == 2
    assert "부모가 자식보다 작아도 되나요?" in concept["questions"]


def test_the_response_carries_no_author_anywhere(prof_client, offering, user):
    """학생 이름이 응답 어디에도 없어야 한다 — 화면이 실수로 그릴 수도 없게."""
    question = make_question(offering, user, 3, "제 질문입니다")
    WeekReport.objects.create(
        class_offering=offering, week=3,
        concepts=[{"name": "힙 순서 속성", "question_ids": [question.id]}],
    )

    response = prof_client.get(detail_url(offering, 3))

    assert user.name not in str(response.data)
    assert user.username not in str(response.data)


def test_archive_rewrite_is_what_the_professor_reads(prof_client, offering, user):
    """대화 중 나온 "그럼 왜 O(n)이야?"는 그대로는 아무 뜻도 주지 못한다."""
    question = make_question(offering, user, 3, "그럼 왜 O(n)이야?",
                             archived_content="build-heap이 왜 O(n)인가요?")
    WeekReport.objects.create(
        class_offering=offering, week=3,
        concepts=[{"name": "build-heap", "question_ids": [question.id]}],
    )

    response = prof_client.get(detail_url(offering, 3))

    (concept,) = response.data["concepts"]
    assert concept["questions"] == ["build-heap이 왜 O(n)인가요?"]


def test_enrolled_student_cannot_open_the_report(auth_client, offering, user, enrollment):
    make_question(offering, user, 3, "질문")
    WeekReport.objects.create(class_offering=offering, week=3)

    assert auth_client.get(detail_url(offering, 3)).status_code == 403
    assert auth_client.get(list_url(offering)).status_code == 403


def test_a_professor_of_another_course_cannot_open_it(prof_client, offering, user, db):
    """문은 강좌마다 따로 열린다 — 교수라는 사실 하나로 남의 수업이 열리지 않는다."""
    from classes.models import ClassOffering

    other = ClassOffering.objects.create(
        year=2026, semester="2학기", course_code="999999", section="001",
        dept="컴퓨터공학과", name="남의수업", professor="다른교수",
    )
    make_question(other, user, 3, "질문")

    assert prof_client.get(detail_url(other, 3)).status_code == 403


def test_opening_a_week_with_no_report_builds_one(prof_client, offering, user):
    """리포트는 조회할 때 만든다. 별도 스케줄러를 들이지 않는다 — 요약과 같은 패턴."""
    make_question(offering, user, 3, "아직 리포트가 없는 주차의 질문")

    response = prof_client.get(detail_url(offering, 3))

    assert response.status_code == 200
    assert WeekReport.objects.filter(class_offering=offering, week=3).exists()
    # 키가 없는 환경이라 개념 분류는 못 했다. 질문은 그대로 보인다.
    assert response.data["untagged"] == ["아직 리포트가 없는 주차의 질문"]


def test_an_existing_report_is_not_rebuilt(prof_client, offering, user):
    """열 때마다 다시 구우면 같은 주차가 열 때마다 다르게 보인다."""
    question = make_question(offering, user, 3, "질문")
    WeekReport.objects.create(
        class_offering=offering, week=3, summary="이미 만들어 둔 요약",
        concepts=[{"name": "굽지 않았다는 증거", "question_ids": [question.id]}],
    )

    response = prof_client.get(detail_url(offering, 3))

    assert response.data["summary"] == "이미 만들어 둔 요약"
    assert response.data["concepts"][0]["name"] == "굽지 않았다는 증거"


def test_a_week_nobody_asked_about_is_404(prof_client, offering):
    """질문이 없는 주차에 빈 리포트를 그리면 "아무도 막히지 않았다"로 읽힌다."""
    assert prof_client.get(detail_url(offering, 7)).status_code == 404


def test_week_outside_the_semester_is_refused(prof_client, offering):
    assert prof_client.get(detail_url(offering, 0)).status_code == 400
    assert prof_client.get(detail_url(offering, 99)).status_code == 400


def test_the_list_shows_only_weeks_that_have_questions(prof_client, offering, user):
    make_question(offering, user, 3, "3주차 질문")
    make_question(offering, user, 3, "3주차 질문 둘")
    make_question(offering, user, 5, "5주차 질문")
    make_question(offering, user, 6, "내려간 질문", archived=False)

    response = prof_client.get(list_url(offering))

    assert response.status_code == 200
    assert [row["week"] for row in response.data] == [3, 5]
    assert response.data[0]["question_count"] == 2


def test_the_list_says_whether_a_report_has_been_built(prof_client, offering, user):
    """화면이 "리포트 준비됨"과 "열면 만들어짐"을 다르게 그릴 수 있어야 한다."""
    make_question(offering, user, 3, "3주차 질문")
    make_question(offering, user, 5, "5주차 질문")
    WeekReport.objects.create(class_offering=offering, week=3)

    rows = {row["week"]: row for row in prof_client.get(list_url(offering)).data}

    assert rows[3]["has_report"] is True
    assert rows[5]["has_report"] is False
