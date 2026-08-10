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
    assert response.json() == {
        "student_id": "20211234", "name": "서현정", "major": "", "sejong_verified": False,
    }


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
    # 로그인이 실제로 세션을 열었다
    assert client.session.get("_auth_user_id") == str(user.pk)

    logout = client.post("/api/auth/logout")
    assert logout.status_code == 204
    # 로그아웃이 실제로 세션을 닫았다
    assert "_auth_user_id" not in client.session


@pytest.mark.django_db
def test_login_rejects_wrong_password(client, user):
    response = client.post("/api/auth/login", {
        "student_id": "20211234", "password": "틀린비번",
    }, format="json")

    assert response.status_code == 400


@pytest.mark.django_db
def test_csrf_flow_like_a_real_browser(user):
    """로그인 응답이 csrftoken 쿠키를 굽고, 그걸 헤더로 돌려주면 인증 POST가 통한다.

    프론트 계약: 쿠키의 csrftoken 값을 X-CSRFToken 헤더로 보낸다.
    """
    client = APIClient(enforce_csrf_checks=True)

    login = client.post("/api/auth/login", {
        "student_id": "20211234", "password": "pw1234",
    }, format="json")
    assert login.status_code == 200
    assert "csrftoken" in login.cookies  # login()의 rotate_token이 굽는다

    token = login.cookies["csrftoken"].value
    logout = client.post("/api/auth/logout", HTTP_X_CSRFTOKEN=token)
    assert logout.status_code == 204


@pytest.mark.django_db
def test_me_returns_current_account(user):
    logged_in = APIClient()
    logged_in.force_authenticate(user=user)

    response = logged_in.get("/api/auth/me")

    assert response.status_code == 200
    assert response.json() == {
        "student_id": "20211234", "name": "서현정", "major": "", "sejong_verified": False,
    }


@pytest.mark.django_db
def test_me_requires_login(client):
    """비로그인 요청은 401이어야 한다 — 403은 권한 거부(PermissionDenied)의 몫이다."""
    response = client.get("/api/auth/me")

    assert response.status_code == 401
