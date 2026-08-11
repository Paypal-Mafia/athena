"""세종대 구성원 확인 — 판정이 셋으로 갈리는지, 남의 사이트가 어떻게 무너져도
서버가 500을 내지 않는지 본다. 실제 세종대 사이트는 부르지 않는다(seam 교체).
"""
from collections import namedtuple

import pytest

from accounts.services import sejong_member as sm

# sejong_univ_auth.AuthResponse와 같은 필드. 패키지 없이도 이 테스트가 돈다.
AuthResponse = namedtuple(
    "AuthResponse", "success is_auth status_code code body authenticator"
)


def response(is_auth, *, code="success", body=None, authenticator="DosejongSession"):
    return AuthResponse(
        success=is_auth is not None, is_auth=is_auth, status_code=200,
        code=code, body=body if body is not None else {}, authenticator=authenticator,
    )


def returning(value):
    """seam 대역. 호출 인자를 기록해 '비밀번호를 그대로 넘겼는가'까지 볼 수 있게 한다."""
    calls = []

    def call(student_id, password):
        calls.append((student_id, password))
        if isinstance(value, Exception):
            raise value
        return value

    call.calls = calls
    return call


def test_verified_member_carries_school_given_name_and_major():
    verdict = sm.verify("20211234", "포털비번", call=returning(
        response(True, body={"name": "서현정", "major": "컴퓨터공학과"})
    ))

    assert verdict.verified is True
    assert (verdict.name, verdict.major) == ("서현정", "컴퓨터공학과")
    assert verdict.authenticator == "DosejongSession"


def test_wrong_credentials_are_refused_not_unknown():
    verdict = sm.verify("20211234", "틀린비번", call=returning(
        response(False, code="auth_failed")
    ))

    assert verdict.verified is False  # None이면 안 된다 - 400과 503이 갈리는 지점
    assert verdict.reason == "auth_failed"


def test_school_server_trouble_is_unknown_not_refusal():
    """학교가 답을 못 준 것과 비밀번호가 틀린 것은 다른 사건이다."""
    verdict = sm.verify("20211234", "포털비번", call=returning(
        response(None, code="unknown_server_error")
    ))

    assert verdict.verified is None
    assert verdict.verified is not False


def test_list_of_failures_does_not_crash():
    """auth()는 모든 방식이 확인 불가로 끝나면 AuthResponse가 아니라 목록을 준다.

    이걸 모르고 .is_auth를 읽으면 학교가 흔들리는 바로 그 순간에 500이 난다.
    """
    verdict = sm.verify("20211234", "포털비번", call=returning([
        response(None, code="timeout", authenticator="PortalSSOToken"),
        response(None, code="unknown_issue", authenticator="ClassicSession"),
    ]))

    assert verdict.verified is None
    assert "timeout" in verdict.reason


def test_network_failure_becomes_unknown_and_names_the_cause():
    class ConnectionError_(Exception):
        pass

    verdict = sm.verify("20211234", "포털비번", call=returning(ConnectionError_()))

    assert verdict.verified is None
    assert verdict.reason == "ConnectionError_"


def test_missing_package_is_unknown_not_a_crash():
    """선택적 의존성이 안 깔린 서버에서도 가입 경로는 503까지만 간다."""
    verdict = sm.verify("20211234", "포털비번", call=returning(ImportError("no module")))

    assert verdict.verified is None
    assert verdict.reason == "package_missing"


@pytest.mark.parametrize("body", [None, "문자열", 42, ["목록"]])
def test_odd_body_shapes_do_not_crash(body):
    """body는 Any다. 학교 페이지가 바뀌면 dict가 아닌 게 올 수 있다."""
    verdict = sm.verify("20211234", "포털비번", call=returning(response(True, body=body)))

    assert verdict.verified is True
    assert verdict.name == ""


def test_membership_without_a_name_still_counts():
    """PortalSSOToken은 성공해도 이름을 주지 않는다. 구성원인 건 맞다."""
    verdict = sm.verify("20211234", "포털비번", call=returning(
        response(True, body={}, authenticator="PortalSSOToken")
    ))

    assert verdict.verified is True
    assert verdict.name == ""


def test_credentials_reach_the_seam_unchanged():
    call = returning(response(True))
    sm.verify("20211234", "포털비번", call=call)

    assert call.calls == [("20211234", "포털비번")]


def test_name_bearing_methods_come_before_the_nameless_one():
    """패키지 기본값(Manual)은 이름을 안 주는 PortalSSOToken이 맨 앞이라 쓰지 않는다.

    이 순서가 되돌아가면 학교가 확인해 준 이름 대신 사람이 적은 이름을 믿게 된다.
    """
    order = sm._method_order()

    assert order[0] != "PortalSSOToken"
    assert order.index("DosejongSession") < order.index("PortalSSOToken")


def test_dead_endpoint_is_not_in_the_default_order():
    """ClassicSession이 두드리는 userLogin.do는 2026-08-11 기준 404다.

    켜 두어도 틀린 답은 안 나오지만(라이브러리가 '확인 불가'로 접고 넘어간다) 모든
    가입이 헛걸음 두 번을 먼저 치른다. 학교가 되살리면 환경변수로 되돌린다.
    """
    assert "ClassicSession" not in sm.METHOD_ORDER


def test_method_order_is_configurable(monkeypatch):
    monkeypatch.setenv("QNA_SEJONG_AUTH_METHODS", "ClassicSession, DosejongSession")

    assert sm._method_order() == ("ClassicSession", "DosejongSession")


def test_verification_is_on_unless_turned_off(monkeypatch):
    monkeypatch.delenv("QNA_SEJONG_AUTH", raising=False)
    assert sm.is_required() is True

    monkeypatch.setenv("QNA_SEJONG_AUTH", "0")
    assert sm.is_required() is False
