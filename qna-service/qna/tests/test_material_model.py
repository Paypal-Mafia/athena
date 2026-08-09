"""주차별 강의자료 저장.

원본은 업로더 본인만 본다(저작권). 그래서 자료는 수업이 아니라 **사람에게**
매인다 — 같은 수업을 듣는 두 학생은 각자의 자료를 갖는다.
"""
import pytest
from django.db import IntegrityError

from qna.models import ClassMaterial


@pytest.mark.django_db
def test_material_belongs_to_uploader_not_just_class(user, other_user, offering):
    """같은 수업·같은 주차라도 사람이 다르면 각자의 자료다."""
    mine = ClassMaterial.objects.create(
        owner=user, class_offering=offering, week=5,
        filename="5주차.pdf", pages={"1": "내 자료"},
    )
    theirs = ClassMaterial.objects.create(
        owner=other_user, class_offering=offering, week=5,
        filename="5주차.pdf", pages={"1": "남의 자료"},
    )

    assert mine.pk != theirs.pk
    assert ClassMaterial.objects.filter(owner=user).count() == 1


@pytest.mark.django_db
def test_one_material_per_person_class_week(user, offering):
    """한 사람이 한 주차에 자료를 둘 올릴 수는 없다 — 어느 쪽이 근거인지 모호해진다."""
    ClassMaterial.objects.create(
        owner=user, class_offering=offering, week=5,
        filename="a.pdf", pages={"1": "가"},
    )

    with pytest.raises(IntegrityError):
        ClassMaterial.objects.create(
            owner=user, class_offering=offering, week=5,
            filename="b.pdf", pages={"1": "나"},
        )


@pytest.mark.django_db
def test_page_text_lookup_converts_string_keys(user, offering):
    """pages는 JSON이라 키가 문자열로 저장된다. 조회는 정수 페이지 번호로 한다."""
    m = ClassMaterial.objects.create(
        owner=user, class_offering=offering, week=5,
        filename="a.pdf", pages={"1": "첫 장", "2": "둘째 장"},
    )
    m.refresh_from_db()

    assert m.page_text(2) == "둘째 장"
    assert m.page_text(99) == ""


@pytest.mark.django_db
def test_material_for_returns_none_when_not_uploaded(user, offering):
    assert ClassMaterial.material_for(user, offering, week=5) is None


@pytest.mark.django_db
def test_material_for_finds_only_my_own(user, other_user, offering):
    ClassMaterial.objects.create(
        owner=other_user, class_offering=offering, week=5,
        filename="a.pdf", pages={"1": "남의 자료"},
    )

    assert ClassMaterial.material_for(user, offering, week=5) is None
