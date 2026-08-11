"""가입할 때 세종대 구성원인지 확인한다 — 그리고 포털 비밀번호는 남지 않는다."""
from collections import namedtuple

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from accounts.services import sejong_member

User = get_user_model()

AuthResponse = namedtuple(
    "AuthResponse", "success is_auth status_code code body authenticator"
)

PORTAL_PW = "포털비밀번호!93"


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def sejong(monkeypatch):
    """세종대 확인을 켜고, 대역을 꽂고, 몇 번 불렸는지 세는 손잡이를 준다."""
    monkeypatch.setenv("QNA_SEJONG_AUTH", "1")
    state = {"calls": [], "response": None}

    def call(student_id, password):
        state["calls"].append((student_id, password))
        value = state["response"]
        if isinstance(value, Exception):
            raise value
        return value

    monkeypatch.setattr(sejong_member, "_call_auth", call)

    def answers(is_auth, *, code="success", body=None, who="DosejongSession"):
        state["response"] = AuthResponse(
            success=is_auth is not None, is_auth=is_auth, status_code=200,
            code=code, body=body if body is not None else {}, authenticator=who,
        )

    state["answers"] = answers
    return state


def signup(client, **overrides):
    payload = {
        "student_id": "20211234", "password": "pw1234",
        "name": "적어낸이름", "sejong_password": PORTAL_PW,
    }
    payload.update(overrides)
    return client.post("/api/auth/signup", payload, format="json")


@pytest.mark.django_db
def test_verified_member_gets_an_account_with_the_school_given_name(client, sejong):
    """사람이 적은 이름은 근거가 없고 학교 기록은 근거다. 학교 쪽이 이긴다."""
    sejong["answers"](True, body={"name": "서현정", "major": "컴퓨터공학과"})

    response = signup(client)

    assert response.status_code == 201
    assert response.json()["name"] == "서현정"
    assert response.json()["major"] == "컴퓨터공학과"
    assert response.json()["sejong_verified"] is True

    user = User.objects.get(username="20211234")
    assert user.name == "서현정"
    assert user.sejong_verified_by == "DosejongSession"
    assert user.sejong_verified_at is not None


@pytest.mark.django_db
def test_portal_password_is_never_stored_anywhere(client, sejong):
    """확인에 한 번 쓰고 버린다. write_only는 응답만 가릴 뿐 저장을 막지 않는다.

    그래서 응답이 아니라 실제로 저장된 행을 뒤진다.
    """
    sejong["answers"](True, body={"name": "서현정", "major": "컴퓨터공학과"})
    signup(client)

    user = User.objects.get(username="20211234")
    stored = [str(f.value_from_object(user)) for f in User._meta.fields]

    assert not any(PORTAL_PW in value for value in stored)
    # 우리 서비스 비밀번호로 재사용되지도 않았다 - 두 비밀번호는 별개다
    assert not user.check_password(PORTAL_PW)
    assert user.check_password("pw1234")


@pytest.mark.django_db
def test_wrong_portal_password_is_refused(client, sejong):
    sejong["answers"](False, code="auth_failed")

    response = signup(client)

    assert response.status_code == 400
    assert "올바르지 않습니다" in str(response.json())
    assert not User.objects.filter(username="20211234").exists()


@pytest.mark.django_db
def test_school_outage_is_503_not_a_wrong_password_message(client, sejong):
    """학교가 답을 못 준 것을 '비밀번호가 틀렸다'로 돌려주면 안 된다.

    그렇게 하면 학교 서버가 흔들리는 동안 멀쩡한 학생이 자기 비밀번호를 의심한다.
    """
    sejong["answers"](None, code="unknown_server_error")

    response = signup(client)

    assert response.status_code == 503
    assert "비밀번호" not in str(response.json())
    assert not User.objects.filter(username="20211234").exists()


@pytest.mark.django_db
def test_network_failure_is_also_503(client, sejong):
    sejong["response"] = OSError("connection reset")

    assert signup(client).status_code == 503


@pytest.mark.django_db
def test_signup_without_portal_password_is_rejected_while_verification_is_on(client, sejong):
    response = signup(client, sejong_password="")

    assert response.status_code == 400
    assert "세종대 포털 비밀번호" in str(response.json())
    assert sejong["calls"] == []  # 부를 것도 없이 막힌다


@pytest.mark.django_db
def test_membership_without_a_name_keeps_the_typed_name(client, sejong):
    """PortalSSOToken은 확인은 해 주지만 이름을 안 준다. 이름 칸이 비면 안 된다."""
    sejong["answers"](True, body={}, who="PortalSSOToken")

    response = signup(client)

    assert response.status_code == 201
    assert response.json()["name"] == "적어낸이름"
    assert User.objects.get(username="20211234").is_sejong_verified is True


@pytest.mark.django_db
def test_duplicate_student_id_never_forwards_credentials(client, user, sejong):
    """이미 가입된 학번이면 남의 학교에 비밀번호를 들고 갈 이유가 없다."""
    response = signup(client)

    assert response.status_code == 400
    assert "이미 가입된 학번입니다." in str(response.json())
    assert sejong["calls"] == []


@pytest.mark.django_db
def test_login_does_not_call_sejong(client, sejong):
    """확인은 가입 때 한 번. 매번 부르면 포털 비밀번호가 로그인 횟수만큼 지나간다."""
    sejong["answers"](True, body={"name": "서현정", "major": "컴퓨터공학과"})
    signup(client)
    sejong["calls"].clear()

    login = client.post("/api/auth/login", {
        "student_id": "20211234", "password": "pw1234",
    }, format="json")

    assert login.status_code == 200
    assert sejong["calls"] == []


@pytest.mark.django_db
def test_credentials_go_to_the_school_unchanged(client, sejong):
    sejong["answers"](True, body={"name": "서현정", "major": "컴퓨터공학과"})

    signup(client)

    assert sejong["calls"] == [("20211234", PORTAL_PW)]


@pytest.mark.django_db
def test_verification_off_keeps_the_old_signup_working(client, monkeypatch):
    """확인을 끈 서버에서는 예전 계약 그대로 가입된다 - 다만 확인 배지는 없다."""
    monkeypatch.setenv("QNA_SEJONG_AUTH", "0")

    response = client.post("/api/auth/signup", {
        "student_id": "20215555", "password": "pw1234", "name": "확인안된사람",
    }, format="json")

    assert response.status_code == 201
    assert response.json()["sejong_verified"] is False
    assert User.objects.get(username="20215555").sejong_verified_at is None


@pytest.mark.django_db
def test_existing_accounts_still_log_in_after_the_change(client, user):
    """마이그레이션 전에 만들어진 계정은 확인 흔적이 없다. 로그인은 그대로 된다."""
    assert user.is_sejong_verified is False

    login = client.post("/api/auth/login", {
        "student_id": "20211234", "password": "pw1234",
    }, format="json")

    assert login.status_code == 200
    assert login.json()["sejong_verified"] is False
