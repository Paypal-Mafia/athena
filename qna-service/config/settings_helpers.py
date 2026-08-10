"""settings.py가 쓰는 순수 함수들. 설정 파일은 import 시점에 돌아 테스트하기
어려우므로, 판단이 들어가는 부분만 여기로 빼서 시험한다."""

# Vite 개발 서버. README의 로컬 실행법이 이 오리진에서 /api를 :8000으로 프록시한다.
DEV_SERVER_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]


def trusted_csrf_origins(env_value, debug):
    """CSRF_TRUSTED_ORIGINS 목록.

    프록시는 Origin 헤더를 그대로 넘기므로, 개발 중에는 Vite 오리진을 신뢰하지
    않으면 로그인 뒤의 모든 POST가 403이 된다. 로그인 자체는 세션이 아직 없어
    CSRF 검사를 타지 않고 통과하기 때문에, 이 문제는 로그인 이후에야 드러난다.

    배포(DEBUG=False)에는 개발 오리진이 절대 들어가지 않는다.
    """
    origins = [origin.strip() for origin in env_value.split(",") if origin.strip()]
    if debug:
        origins += [o for o in DEV_SERVER_ORIGINS if o not in origins]
    return origins
