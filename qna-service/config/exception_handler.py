"""DRF의 인증 실패 상태코드를 401로 정정하는 커스텀 예외 핸들러.

DRF는 `APIView.handle_exception`에서 `NotAuthenticated`/`AuthenticationFailed`를
잡으면 인증자의 `WWW-Authenticate` 헤더 유무로 401/403을 가른다. 우리가 쓰는
`SessionAuthentication`은 그 헤더를 주지 않으므로(브라우저 기본 인증창을 띄우지
않으려는 DRF의 의도적 설계다), 이 프로젝트의 모든 "로그인 안 함" 응답이 403으로
나가버린다.

문제는 이 서버가 진짜 권한 거부(`qna/permissions.py`의 `PermissionDenied` —
"수강 중인 수업만 볼 수 있습니다" 등)에도 403을 쓴다는 것이다. 프론트(api.js)는
전역 로그아웃 트리거를 상태코드로 구분해야 하므로, 두 403이 같은 코드로
뭉쳐 있으면 로그인은 돼 있지만 권한이 없는 학생까지 로그인 화면으로
쫓겨난다. 그래서 인증 실패만 여기서 401로 되돌리고, PermissionDenied를 비롯한
나머지 응답은 DRF 기본 처리 그대로 둔다. 응답 본문 모양(`{"detail": ...}`)은
바뀌지 않는다 — status_code만 고친다.
"""
from rest_framework.exceptions import AuthenticationFailed, NotAuthenticated
from rest_framework.views import exception_handler as default_exception_handler


def custom_exception_handler(exc, context):
    response = default_exception_handler(exc, context)
    if response is not None and isinstance(exc, (NotAuthenticated, AuthenticationFailed)):
        response.status_code = 401
    return response
