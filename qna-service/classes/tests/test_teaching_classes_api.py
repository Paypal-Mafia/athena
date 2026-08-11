"""내가 가르치는 강좌 목록 — 교수님이 들어오는 문.

`/classes/mine`은 수강등록을 본다. 교수는 자기 수업에 등록하지 않으므로 그 목록이
항상 비고, 리포트 화면까지 갈 길이 없다. 그래서 문을 따로 낸다.

판정 근거는 `qna.permissions.require_teaching`과 같다 — 학교가 확인해 준 이름·학과와
공식 시간표의 메인교수명·개설학과. 목록과 문이 다른 근거를 쓰면 목록에 보이는데
열리지 않는 강좌가 생긴다.
"""
import pytest
from classes.models import ClassOffering
from rest_framework.test import APIClient

URL = "/api/classes/teaching"


@pytest.fixture
def prof_client(professor):
    client = APIClient()
    client.force_authenticate(user=professor)
    return client


def test_offerings_this_professor_teaches_are_listed(prof_client, offering):
    response = prof_client.get(URL)

    assert response.status_code == 200
    assert [row["id"] for row in response.data] == [offering.id]


def test_another_professors_course_is_not_listed(prof_client, offering, db):
    ClassOffering.objects.create(
        year=2026, semester="2학기", course_code="999999", section="001",
        dept="컴퓨터공학과", name="남의수업", professor="다른교수",
    )

    response = prof_client.get(URL)

    assert [row["name"] for row in response.data] == [offering.name]


def test_same_name_in_another_department_is_not_listed(prof_client, offering, professor):
    professor.major = "전자정보통신공학과"
    professor.save(update_fields=["major"])

    assert prof_client.get(URL).data == []


def test_an_account_without_a_verified_name_teaches_nothing(prof_client, offering, professor):
    """`PortalSSOToken`으로 확인된 계정은 이름이 빈칸이다.

    빈 이름으로 대조하면 메인교수명이 비어 있는 강좌가 전부 걸려 나온다.
    """
    professor.name = ""
    professor.save(update_fields=["name"])

    assert prof_client.get(URL).data == []


def test_a_student_teaches_nothing(auth_client, offering, enrollment):
    """수강등록은 이 목록에 아무 힘도 없다."""
    assert auth_client.get(URL).data == []


def test_past_semesters_are_not_listed(prof_client, offering, db):
    """`/classes/mine`과 같은 기준 — 이번 학기만."""
    ClassOffering.objects.create(
        year=2025, semester="1학기", course_code="011839", section="001",
        dept="컴퓨터공학과", name="지난학기수업", professor="김효숙",
    )

    assert [row["id"] for row in prof_client.get(URL).data] == [offering.id]
