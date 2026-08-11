"""누가 어떤 강좌를 가르치는가 — 이 판정이 사는 유일한 곳.

**왜 계정에 '교수' 플래그가 없는가.** 세종대 구성원 확인은 신분을 주지 않는다. 네
인증 방식(`PortalSSOToken`·`DosejongSession`·`MoodlerSession`·`ClassicSession`) 어디에도
학생/교수를 가르는 필드가 없다 — `ClassicSession`의 `status`는 재학/휴학/수료이지
신분이 아니고, 그 방식은 주소가 죽어 있다(accounts/services/sejong_member.py).

그래서 물을 수 있는 유일한 근거가 **공식 강의시간표의 메인교수명**이다. 학교가
확인해 준 이름·학과가 그 강좌의 `(professor, dept)`와 맞으면 그 강좌의 교수로 본다.

**강좌마다 되묻는 구조가 요점이다.** 계정에 플래그를 세우면 그 하나가 학교 전체
강좌를 연다. 여기서는 통과해도 자기 강좌만 열린다.

**목록과 문이 같은 함수를 써야 한다.** 다른 근거를 쓰면 목록에는 보이는데 열리지
않는 강좌가 생기고, 그걸 본 사람은 서비스가 고장 났다고 읽는다.

**남은 구멍(명시):** 같은 학과 동명이인 학생은 뚫는다. 이름·학과 위에 더 얹을 축이
시간표에 없다. 실제 교수님을 들이려면 여기에 사람 승인 게이트가 붙어야 한다.
"""


def _identity(user):
    """(이름, 학과). 둘 중 하나라도 비면 None — 대조할 수 없다.

    빈 값을 대조에 넣으면 메인교수명이 비어 있는 강좌(엑셀에 실재한다)와
    맞아떨어져 아무나 교수가 된다. `PortalSSOToken`으로 확인된 계정은 이름이
    빈칸이라 여기서 걸린다.
    """
    name = (getattr(user, "name", "") or "").strip()
    major = (getattr(user, "major", "") or "").strip()
    return (name, major) if name and major else None


def teaches(user, offering):
    """이 사람이 이 강좌의 메인교수인가."""
    identity = _identity(user)
    if identity is None:
        return False
    listed = (offering.professor or "").strip()
    if not listed:
        return False  # 대조할 것이 없는 강좌는 아무에게도 열리지 않는다
    return identity == (listed, (offering.dept or "").strip())


def taught_by(user, queryset):
    """이 사람이 가르치는 강좌만 남긴 질의. 대조 불가면 빈 질의.

    `teaches`와 같은 규칙을 SQL로 옮긴 것이다. 공백은 파이썬 쪽에서만 벗길 수
    있어서(엑셀 적재값에 공백이 붙어 오는 일이 있다) 후보를 좁힌 뒤 마지막
    판정은 `teaches`에 맡긴다 — 규칙이 둘로 갈라지지 않게.
    """
    identity = _identity(user)
    if identity is None:
        return queryset.none()
    name, major = identity
    # 공백까지 감안해 넉넉히 좁히고(icontains가 아니라 정확 일치 + 공백 판),
    # 남은 것은 아래에서 teaches로 가른다.
    candidates = queryset.filter(dept=major).exclude(professor="")
    keep = [offering.id for offering in candidates if teaches(user, offering)]
    return queryset.filter(id__in=keep)
