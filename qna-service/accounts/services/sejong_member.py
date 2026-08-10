"""세종대 구성원인지 확인한다 — 딱 거기까지 한다.

## 왜 필요한가

지금 가입 폼의 학번과 이름은 사람이 손으로 적는 칸이다. 아무 숫자나 넣어도 계정이
만들어지고, 그 계정으로 남의 강의자료를 열어 볼 수 있다. 이 서비스가 강의자료를 다루는
근거는 저작권법 25조(수업 목적 이용)이고, 그 문은 "수업을 받는 자"에게만 열려 있다.
확인되지 않은 학번은 그 문 밖이다.

## 이건 OAuth가 아니다. 그래도 구성원 확인은 된다

세종대는 외부 서비스에 내주는 OAuth 제공자를 운영하지 않는다. `iml1111/sejong-univ-auth`가
하는 일은 학생이 준 포털 자격증명으로 세종대 사이트에 대신 로그인해 보고, 로그인이 되면
구성원으로 판정하는 것이다(credential forwarding). 토큰을 받아 오는 게 아니라 비밀번호를
대신 들고 가는 방식이라, 아래 둘을 코드로 못 박는다.

- **포털 비밀번호는 저장하지 않는다.** 요청 메모리에서 한 번 쓰고 버린다. 우리 서비스
  비밀번호는 따로 받는다. 로그인 경로는 이 모듈을 아예 부르지 않는다 — 확인은 가입 때
  한 번뿐이고, 그래서 비밀번호가 우리 쪽을 지나가는 순간도 평생 한 번뿐이다.
- **남기는 것은 확인 시각과 확인 방식뿐이다.** "언제, 어느 사이트로 확인했는가"만 남는다.

## 답은 셋이다 — 확인 / 거부 / 확인 불가

`schedule_agrees`가 None과 False를 구별하는 것과 같은 이유다. 세종대 사이트가 죽어서
답을 못 받은 것과 비밀번호가 틀린 것은 완전히 다른 사건인데, 둘 다 "확인 실패"로 뭉치면
학교 서버가 흔들릴 때마다 멀쩡한 학생이 "비밀번호가 틀렸다"는 말을 듣는다. 거부는 400,
확인 불가는 503으로 갈라져야 사용자가 다음에 뭘 해야 할지 안다.

## 순서를 왜 바꿨나

패키지 기본값 `Manual`은 평균 응답이 빠른 순서(`PortalSSOToken` → `ClassicSession` →
`MoodlerSession` → `DosejongSession`)로 돈다. 그런데 맨 앞의 `PortalSSOToken`은 성공해도
이름·학과를 주지 않는다. 기본값을 그대로 쓰면 대부분의 가입에서 학교가 확인해 준 이름을
못 받고, 결국 지금처럼 사람이 적은 이름을 그대로 믿게 된다. 그래서 이름을 주는 방식을
앞에 세우고 `PortalSSOToken`은 마지막 보루로 둔다 — 이름은 못 주지만 구성원 확인은 되니까.
가입은 평생 한 번이라 몇 초 더 걸리는 쪽을 택했다.

`ClassicSession`은 기본 순서에서 뺐다. 2026-08-11에 확인한 결과 그 방식이 두드리는
`https://classic.sejong.ac.kr/userLogin.do`가 GET·POST 모두 404다(사이트가 `/classic/`
아래로 옮겨갔다). 죽은 주소를 앞에 세우면 모든 가입이 헛걸음 두 번과 그만큼의 지연을
먼저 치른다. 라이브러리는 404를 '확인 불가'로 접고 다음 방식으로 넘어가므로 켜 두어도
틀린 답이 나오지는 않는다 — 순전히 시간 문제라 뺐다. 학교가 되살리면
`QNA_SEJONG_AUTH_METHODS`로 되돌릴 수 있다.

학년·재학상태는 `ClassicSession`만 준다. 방식마다 다른 값을 계정에 남기면 "이 칸이 비어
있다"가 휴학인지 그날 그 사이트가 느렸던 것인지 구별되지 않아, 네 방식 모두가 주는
이름·학과만 저장한다.

## 이 패키지는 선택적 의존성이다

`sejong-univ-auth`(0.3.4, 2022-05-13이 마지막 릴리스)는 세종대 사이트 HTML을 긁는
방식이라 학교가 화면을 바꾸면 깨진다. `ClassicSession`이 이미 그렇게 깨졌다. 그래서
import는 함수 안에서만 하고, 패키지가 없거나 깨져도 서버는 뜬다 — 그때는 가입이
"확인 불가"(503)가 될 뿐 나머지 기능은 멀쩡하다.

남은 세 주소는 2026-08-11 기준 응답한다(portal 200 / do 200 / moodler 303). 다만
**주소가 살아 있다는 것과 로그인이 실제로 뚫린다는 것은 다르다** — 후자는 진짜 세종대
계정으로 한 번 넣어 봐야만 확인된다. 이 모듈의 테스트는 seam 아래(우리 코드)만 증명한다.
"""
import os
from dataclasses import dataclass

# 이름을 주는 방식을 앞에, 이름을 안 주는 마지막 보루를 뒤에. ClassicSession은 주소가
# 죽어서 제외 — 되살아나면 QNA_SEJONG_AUTH_METHODS로 되돌린다. 위 문단 참고.
METHOD_ORDER = ("DosejongSession", "MoodlerSession", "PortalSSOToken")


@dataclass(frozen=True)
class Verdict:
    """확인 결과.

    verified: True 구성원 확인 / False 자격증명 거부 / None 확인 불가.
    None을 False로 접지 말 것 — 그러면 학교 서버 장애가 "비밀번호 틀림"으로 둔갑한다.
    """

    verified: bool | None
    name: str = ""
    major: str = ""
    authenticator: str = ""
    reason: str = ""


def is_required() -> bool:
    """가입에 세종대 확인을 요구할지. 끄는 쪽이 명시적이어야 해서 기본이 켜짐이다."""
    return os.environ.get("QNA_SEJONG_AUTH", "1") != "0"


def _method_order():
    raw = os.environ.get("QNA_SEJONG_AUTH_METHODS", "")
    names = [n.strip() for n in raw.split(",") if n.strip()]
    return tuple(names) or METHOD_ORDER


def _call_auth(student_id: str, password: str):
    """외부 패키지와 네트워크를 만나는 유일한 지점 — 테스트는 여기를 갈아끼운다."""
    import sejong_univ_auth as sua

    methods = [getattr(sua, name) for name in _method_order()]
    return sua.auth(student_id, password, methods=methods)


def _text(value) -> str:
    return value.strip() if isinstance(value, str) else ""


def _read(response) -> Verdict:
    """AuthResponse(또는 실패 목록)를 세 갈래 판정으로 옮긴다."""
    # auth()는 모든 방식이 '확인 불가'로 끝나면 AuthResponse가 아니라 실패 응답 목록을
    # 돌려준다. 이걸 모르고 .is_auth를 읽으면 학교가 흔들리는 바로 그 순간에 500이 난다.
    # tuple까지 받으면 안 된다 — AuthResponse 자신이 namedtuple이라 성공 응답이 접힌다.
    if isinstance(response, list):
        codes = [_text(getattr(r, "code", "")) for r in response]
        return Verdict(None, reason=",".join(c for c in codes if c) or "no_response")

    is_auth = getattr(response, "is_auth", None)
    used = _text(getattr(response, "authenticator", ""))
    code = _text(getattr(response, "code", ""))

    if is_auth is False:
        return Verdict(False, authenticator=used, reason=code or "auth_failed")
    if is_auth is not True:
        return Verdict(None, authenticator=used, reason=code or "unknown")

    body = getattr(response, "body", None)
    body = body if isinstance(body, dict) else {}
    return Verdict(
        True,
        name=_text(body.get("name")),
        major=_text(body.get("major")),
        authenticator=used,
    )


def verify(student_id: str, password: str, *, call=None) -> Verdict:
    """포털 자격증명으로 구성원인지 확인한다. 비밀번호는 여기서만 살고 여기서 죽는다.

    네트워크 예외는 밖으로 내보내지 않고 '확인 불가'로 접는다. 이 seam 너머는 남의
    사이트라서 무엇이 날아올지 우리가 정할 수 없고, 그 불확실성이 곧 None의 의미다.
    다만 예외의 종류는 reason에 남긴다 — 로그에 남는 건 그 이름뿐, 자격증명은 아니다.
    """
    caller = call or _call_auth
    try:
        response = caller(student_id, password)
    except ImportError:
        return Verdict(None, reason="package_missing")
    except Exception as exc:  # 남의 사이트가 던지는 것까지 우리가 열거할 수는 없다
        return Verdict(None, reason=type(exc).__name__)
    return _read(response)
