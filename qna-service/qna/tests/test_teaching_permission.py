"""교수 문 — 자기 강좌만 열린다.

이 문의 근거는 **공식 시간표의 메인교수명**이다. 학번 하나에 "나는 교수다" 플래그를
세우는 방식이 아니라, 강좌마다 그 강좌의 교수인지 되묻는다. 그래서 통과해도 남의
강좌는 못 열고, 학교가 확인해 준 이름이 없으면 아예 못 열린다.

세종대 확인은 신분(학생/교수)을 주지 않는다. 네 인증 방식 어디에도 그 필드가 없다.
그래서 "교수인가"를 물을 수 있는 유일한 근거가 이름·학과와 시간표의 대조다.
"""
import pytest
from rest_framework.exceptions import PermissionDenied

from qna.permissions import require_teaching


def test_main_professor_of_the_offering_passes(professor, offering):
    """시간표의 메인교수명·개설학과와 이름·학과가 맞으면 통과."""
    assert require_teaching(professor, offering.id) == offering


def test_enrolled_student_is_refused(user, offering, enrollment):
    """수강생은 이 문을 열 수 없다 — 수강등록은 학생 쪽 문의 열쇠다."""
    with pytest.raises(PermissionDenied):
        require_teaching(user, offering.id)


def test_nameless_account_is_refused(professor, offering):
    """PortalSSOToken으로 확인된 계정은 이름이 빈칸이다.

    빈 이름을 대조에 넣으면 메인교수명이 비어 있는 강좌(엑셀에 실재한다)와
    맞아떨어져 아무나 교수가 된다.
    """
    professor.name = ""
    professor.save(update_fields=["name"])

    with pytest.raises(PermissionDenied):
        require_teaching(professor, offering.id)


def test_offering_without_a_listed_professor_is_refused(professor, offering):
    """메인교수명이 비어 있는 강좌는 대조할 것이 없으니 아무에게도 안 열린다."""
    offering.professor = ""
    offering.save(update_fields=["professor"])

    with pytest.raises(PermissionDenied):
        require_teaching(professor, offering.id)


def test_same_name_in_another_department_is_refused(professor, offering):
    """이름만 같고 학과가 다르면 통과하지 못한다 — 대조축은 이름 하나가 아니다."""
    professor.major = "전자정보통신공학과"
    professor.save(update_fields=["major"])

    with pytest.raises(PermissionDenied):
        require_teaching(professor, offering.id)


def test_account_without_a_verified_major_is_refused(professor, offering):
    """학과가 비면 학과축이 사라져 이름만으로 뚫린다."""
    professor.major = ""
    professor.save(update_fields=["major"])

    with pytest.raises(PermissionDenied):
        require_teaching(professor, offering.id)


def test_surrounding_whitespace_does_not_break_the_match(professor, offering):
    """엑셀 적재값에 공백이 붙어 오는 일이 있다. 그 공백이 교수를 막아서는 안 된다."""
    offering.professor = " 김효숙 "
    offering.save(update_fields=["professor"])

    assert require_teaching(professor, offering.id) == offering
