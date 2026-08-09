import pytest
from rest_framework.test import APIClient

from classes.models import ClassOffering, Enrollment


@pytest.mark.django_db
def test_search_by_course_name(auth_client, offering):
    response = auth_client.get("/api/classes/search", {"q": "전공탐색"})

    assert response.status_code == 200
    assert [row["id"] for row in response.json()] == [offering.id]


@pytest.mark.django_db
def test_search_by_course_code(auth_client, offering):
    response = auth_client.get("/api/classes/search", {"q": "011839"})

    assert [row["id"] for row in response.json()] == [offering.id]


@pytest.mark.django_db
def test_search_excludes_other_semesters(auth_client, offering):
    """CURRENT_SEMESTER(2026, 2학기)가 아닌 강좌는 검색에 안 나온다."""
    ClassOffering.objects.create(
        year=2025, semester="2학기", course_code="011839", section="001",
        dept="컴퓨터공학과", name="세종인을위한전공탐색",
    )

    response = auth_client.get("/api/classes/search", {"q": "전공탐색"})

    assert [row["id"] for row in response.json()] == [offering.id]


@pytest.mark.django_db
def test_search_with_no_match_returns_empty(auth_client, offering):
    response = auth_client.get("/api/classes/search", {"q": "없는과목"})

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.django_db
def test_search_requires_login(offering):
    """비로그인 요청은 401이어야 한다 — 403은 권한 거부(PermissionDenied)의 몫이다."""
    response = APIClient().get("/api/classes/search", {"q": "전공탐색"})

    assert response.status_code == 401


@pytest.mark.django_db
def test_enroll_then_appears_in_mine(auth_client, user, offering):
    enroll = auth_client.post(f"/api/classes/{offering.id}/enroll")
    assert enroll.status_code == 201

    mine = auth_client.get("/api/classes/mine")
    assert [row["id"] for row in mine.json()] == [offering.id]


@pytest.mark.django_db
def test_enrolling_twice_is_rejected(auth_client, offering, enrollment):
    response = auth_client.post(f"/api/classes/{offering.id}/enroll")

    assert response.status_code == 400


@pytest.mark.django_db
def test_unenroll_removes_from_mine(auth_client, offering, enrollment):
    response = auth_client.delete(f"/api/classes/{offering.id}/enroll")
    assert response.status_code == 204

    assert Enrollment.objects.count() == 0
    assert auth_client.get("/api/classes/mine").json() == []


@pytest.mark.django_db
def test_unenroll_without_enrollment_is_404(auth_client, offering):
    response = auth_client.delete(f"/api/classes/{offering.id}/enroll")

    assert response.status_code == 404


@pytest.mark.django_db
def test_enrolling_past_semester_offering_is_rejected(auth_client):
    past = ClassOffering.objects.create(
        year=2025, semester="2학기", course_code="011839", section="001",
        dept="컴퓨터공학과", name="세종인을위한전공탐색",
    )

    response = auth_client.post(f"/api/classes/{past.id}/enroll")

    assert response.status_code == 400
    assert Enrollment.objects.count() == 0
