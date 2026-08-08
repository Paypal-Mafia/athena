import pytest
from django.db import IntegrityError

from classes.models import ClassOffering


@pytest.mark.django_db
def test_same_five_field_key_is_rejected(offering):
    """(연도, 학기, 학수번호, 분반, 개설학과) 5필드가 같으면 두 번 못 넣는다."""
    with pytest.raises(IntegrityError):
        ClassOffering.objects.create(
            year=2026, semester="2학기", course_code="011839", section="001",
            dept="컴퓨터공학과", name="같은 수업 중복 시도",
        )


@pytest.mark.django_db
def test_same_course_code_in_another_dept_is_allowed(offering):
    """학수번호 011839는 53개 학과가 공동 사용한다. 학과가 다르면 별개 수업이다."""
    other = ClassOffering.objects.create(
        year=2026, semester="2학기", course_code="011839", section="001",
        dept="건축학과", name="세종인을위한전공탐색",
    )

    assert ClassOffering.objects.filter(course_code="011839").count() == 2
    assert other.dept != offering.dept


@pytest.mark.django_db
def test_related_offerings_matches_course_code_and_dept(offering):
    """계보는 학수번호+학과로 묶인다. 연도·학기·분반·교수가 달라도 같은 과목이다."""
    last_year = ClassOffering.objects.create(
        year=2025, semester="2학기", course_code="011839", section="003",
        dept="컴퓨터공학과", name="세종인을위한전공탐색", professor="다른교수",
    )
    another_dept = ClassOffering.objects.create(
        year=2025, semester="2학기", course_code="011839", section="001",
        dept="건축학과", name="세종인을위한전공탐색",
    )

    related = list(offering.related_offerings())

    assert last_year in related
    assert another_dept not in related
    assert offering not in related


@pytest.mark.django_db
def test_related_offerings_is_newest_first(offering):
    old = ClassOffering.objects.create(
        year=2024, semester="1학기", course_code="011839", section="001",
        dept="컴퓨터공학과", name="세종인을위한전공탐색",
    )
    mid = ClassOffering.objects.create(
        year=2025, semester="2학기", course_code="011839", section="001",
        dept="컴퓨터공학과", name="세종인을위한전공탐색",
    )

    assert list(offering.related_offerings()) == [mid, old]
