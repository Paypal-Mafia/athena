"""주차 리포트 저장 — 개념 분류 결과를 붙잡아 둔다.

`concepts.group_by_concept`는 이미 질문을 개념 단위로 묶는다. 지금까지는 커맨드로
찍어 보고 버렸다. 교수님이 화면에서 볼 것이라면 붙잡아 둬야 한다 — 열 때마다
모델을 부르면 (1) 발표장에서 수 초를 기다리고 (2) 같은 주차가 열 때마다 다르게
보이고 (3) 모델이 한 번 실패하면 화면이 빈다.

**질문 원문을 복사하지 않고 id만 담는다.** 원문을 복사하면 질문이 수정될 때 두 벌이
갈라진다. 이 서비스는 대화 중 질문을 아카이브용으로 다시 쓰는 경로가 있어서
(`Question.archived_content`) 그 갈라짐이 실제로 일어난다.
"""
import pytest
from django.db import IntegrityError
from qna.models import Question, WeekReport


def make_question(offering, author, week, content):
    return Question.objects.create(
        class_offering=offering, author=author, week=week, content=content
    )


def test_one_report_per_offering_and_week(offering):
    """같은 강좌 같은 주차에 리포트가 둘이면 어느 쪽이 그 주차인지 모호해진다."""
    WeekReport.objects.create(class_offering=offering, week=3)

    with pytest.raises(IntegrityError):
        WeekReport.objects.create(class_offering=offering, week=3)


def test_concept_rows_carry_the_questions_behind_each_concept(offering, user):
    first = make_question(offering, user, 3, "부모가 자식보다 작아도 되나요?")
    second = make_question(offering, user, 3, "형제 노드끼리는 왜 비교 안 하나요?")
    report = WeekReport.objects.create(
        class_offering=offering, week=3,
        concepts=[{"name": "힙 순서 속성", "question_ids": [first.id, second.id]}],
    )

    (row,) = report.concept_rows()

    assert row["name"] == "힙 순서 속성"
    assert [question.id for question in row["questions"]] == [first.id, second.id]


def test_student_count_counts_people_not_questions(offering, user, other_user):
    """한 사람이 세 번 물었으면 '3명이 막혔다'가 아니다.

    교수가 이 화면에서 읽는 값은 '이 개념에서 몇 명이 걸렸나'다. 질문 건수로
    세면 말 많은 학생 한 명이 반 전체가 막힌 것처럼 보인다.
    """
    mine = [make_question(offering, user, 3, f"질문 {i}") for i in range(3)]
    theirs = make_question(offering, other_user, 3, "저도 여기가 헷갈려요")
    report = WeekReport.objects.create(
        class_offering=offering, week=3,
        concepts=[{"name": "upHeap 연산",
                   "question_ids": [q.id for q in mine] + [theirs.id]}],
    )

    (row,) = report.concept_rows()

    assert row["question_count"] == 4
    assert row["student_count"] == 2


def test_concepts_are_ranked_by_how_many_students_got_stuck(offering, user, other_user):
    """많이 막힌 개념이 위로. 이 순서가 리포트의 요점이다."""
    few = make_question(offering, user, 3, "완전이진트리면 다 힙인가요?")
    many = [make_question(offering, user, 3, "A"), make_question(offering, other_user, 3, "B")]
    report = WeekReport.objects.create(
        class_offering=offering, week=3,
        concepts=[
            {"name": "완전이진트리", "question_ids": [few.id]},
            {"name": "힙 순서 속성", "question_ids": [q.id for q in many]},
        ],
    )

    assert [row["name"] for row in report.concept_rows()] == ["힙 순서 속성", "완전이진트리"]


def test_deleted_questions_drop_out_instead_of_breaking_the_row(offering, user):
    """리포트를 만든 뒤 질문이 사라질 수 있다. 그 자리에서 화면이 죽어선 안 된다."""
    kept = make_question(offering, user, 3, "남는 질문")
    gone = make_question(offering, user, 3, "사라질 질문")
    report = WeekReport.objects.create(
        class_offering=offering, week=3,
        concepts=[{"name": "힙 순서 속성", "question_ids": [kept.id, gone.id]}],
    )
    gone.delete()

    (row,) = report.concept_rows()

    assert [question.id for question in row["questions"]] == [kept.id]
    assert row["question_count"] == 1


def test_a_concept_left_with_no_questions_is_dropped(offering, user):
    """질문이 전부 사라진 개념은 '0명이 막혔다'로 남기지 않고 없앤다."""
    gone = make_question(offering, user, 3, "사라질 질문")
    report = WeekReport.objects.create(
        class_offering=offering, week=3,
        concepts=[{"name": "사라진 개념", "question_ids": [gone.id]}],
    )
    gone.delete()

    assert report.concept_rows() == []


@pytest.mark.parametrize("stored", ["문자열", 42, [{"name": ""}], ["개념"], [{}]])
def test_odd_stored_shapes_do_not_crash_the_screen(offering, stored):
    """저장된 JSON은 예전 판일 수도, 손으로 고쳐진 것일 수도 있다."""
    report = WeekReport.objects.create(class_offering=offering, week=3, concepts=stored)

    assert report.concept_rows() == []
