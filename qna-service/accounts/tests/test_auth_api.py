import pytest
from rest_framework.test import APIClient


@pytest.fixture
def client():
    return APIClient()


@pytest.mark.django_db
def test_signup_creates_account(client):
    response = client.post("/api/auth/signup", {
        "student_id": "20211234", "password": "pw1234", "name": "서현정",
    }, format="json")

    assert response.status_code == 201
    assert response.json() == {"student_id": "20211234", "name": "서현정"}


@pytest.mark.django_db
def test_signup_rejects_duplicate_student_id(client, user):
    response = client.post("/api/auth/signup", {
        "student_id": "20211234", "password": "other", "name": "다른사람",
    }, format="json")

    assert response.status_code == 400
    assert "이미 가입된 학번입니다." in str(response.json())


@pytest.mark.django_db
def test_login_then_logout(client, user):
    login = client.post("/api/auth/login", {
        "student_id": "20211234", "password": "pw1234",
    }, format="json")
    assert login.status_code == 200
    assert login.json()["name"] == "서현정"

    logout = client.post("/api/auth/logout")
    assert logout.status_code == 204


@pytest.mark.django_db
def test_login_rejects_wrong_password(client, user):
    response = client.post("/api/auth/login", {
        "student_id": "20211234", "password": "틀린비번",
    }, format="json")

    assert response.status_code == 400
