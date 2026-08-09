"""DRF가 SessionAuthentication에서 인증 실패를 403으로 내려주는 문제를
정정하는 커스텀 예외 핸들러의 단위 테스트.

DRF는 APIView.handle_exception에서 WWW-Authenticate 헤더가 없는 인증자(우리가
쓰는 SessionAuthentication이 그렇다)를 만나면 NotAuthenticated/
AuthenticationFailed의 status_code를 403으로 미리 바꿔둔 뒤 예외 핸들러를
부른다. 우리 커스텀 핸들러가 받는 시점엔 이미 그렇게 돼 있으므로, 테스트에서도
그 상태를 그대로 재현해서 검증한다.
"""
from rest_framework.exceptions import (
    AuthenticationFailed,
    NotAuthenticated,
    NotFound,
    PermissionDenied,
)
from rest_framework.status import HTTP_403_FORBIDDEN

from config.exception_handler import custom_exception_handler


def _coerced_like_session_auth(exc):
    exc.status_code = HTTP_403_FORBIDDEN
    return exc


def test_not_authenticated_is_normalized_to_401():
    exc = _coerced_like_session_auth(NotAuthenticated())

    response = custom_exception_handler(exc, context={})

    assert response.status_code == 401
    assert response.data == {"detail": exc.detail}


def test_authentication_failed_is_normalized_to_401():
    exc = _coerced_like_session_auth(
        AuthenticationFailed("자격 인증데이터가 올바르지 않습니다.")
    )

    response = custom_exception_handler(exc, context={})

    assert response.status_code == 401


def test_permission_denied_stays_403():
    """수강 미등록·계보 게이트 같은 권한 거부는 그대로 403이어야 한다."""
    exc = PermissionDenied("수강 중인 수업만 볼 수 있습니다.")

    response = custom_exception_handler(exc, context={})

    assert response.status_code == 403
    assert response.data == {"detail": exc.detail}


def test_unrelated_exception_is_untouched():
    exc = NotFound("없음")

    response = custom_exception_handler(exc, context={})

    assert response.status_code == 404
