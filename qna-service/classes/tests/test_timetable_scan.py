"""에브리타임 캡처에서 읽은 과목을 공식 카탈로그에 붙이는 규칙.

여기서 지키는 것은 정확도 숫자가 아니라 **틀리게 붙지 않는다**는 성질이다.
자동 등록이 몇 건이든 좋고, 잘못 붙는 것은 0건이어야 한다 — 잘못 붙으면 그
학생의 질문·답변·자료가 통째로 엉뚱한 강좌에 매달리고, Enrollment를 지워도
그 아래 쌓인 것들은 따라 지워지지 않는다.
"""
import pytest

from classes.models import ClassOffering
from classes.services.timetable_scan import (ScanError, parse_courses, propose,
                                             rank_candidates, schedule_agrees)


def offering(name, professor="", schedule="", room="", section="001", dept="컴퓨터공학과"):
    return ClassOffering(year=2026, semester="2학기", course_code="009954",
                         section=section, dept=dept, name=name,
                         professor=professor, schedule=schedule, room=room)


def payload(**over):
    base = {"name": "알고리즘및실습", "professor": "신동규", "room": "센B202",
            "slots": [{"day": "화", "start": "13:00", "end": "15:00"}]}
    base.update(over)
    return {"courses": [base]}


# ── 읽기 ────────────────────────────────────────────────────

def test_과목을_읽는다():
    (course,) = parse_courses(payload())

    assert course.name == "알고리즘및실습"
    assert course.professor == "신동규"
    assert [(s.day, s.start, s.end) for s in course.slots] == [(1, "13:00", "15:00")]


def test_요일을_숫자로_줘도_읽는다():
    (course,) = parse_courses(payload(slots=[{"day": 3, "start": "9:00", "end": "10:30"}]))

    # 한 자리 시각도 두 자리로 맞춘다 — 카탈로그와 문자열로 비교하기 때문이다.
    assert [(s.day, s.start, s.end) for s in course.slots] == [(3, "09:00", "10:30")]


def test_목록이_아니면_크게_터뜨린다():
    # 반쯤 읽은 시간표로 수강 과목을 제안하면 무엇이 빠졌는지 아무도 모른다.
    with pytest.raises(ScanError):
        parse_courses({"courses": "알고리즘"})


def test_과목명이_비면_터뜨린다():
    with pytest.raises(ScanError):
        parse_courses(payload(name="  "))


def test_읽을_수_없는_요일은_터뜨린다():
    with pytest.raises(ScanError):
        parse_courses(payload(slots=[{"day": "월요일아침", "start": "9:00", "end": "10:00"}]))


def test_읽을_수_없는_시각은_터뜨린다():
    with pytest.raises(ScanError):
        parse_courses(payload(slots=[{"day": "화", "start": "13시", "end": "15:00"}]))


# ── 왕복 확인 ───────────────────────────────────────────────

def test_시간표가_일치하면_통과():
    (course,) = parse_courses(payload())

    assert schedule_agrees(course, offering("알고리즘및실습", schedule="화 13:00~15:00")) is True


def test_시간표가_어긋나면_실패():
    (course,) = parse_courses(payload())

    assert schedule_agrees(course, offering("알고리즘및실습", schedule="수 13:00~15:00")) is False


def test_여러_요일_중_하나만_맞으면_실패():
    (course,) = parse_courses(payload(slots=[
        {"day": "화", "start": "13:00", "end": "15:00"},
        {"day": "목", "start": "13:00", "end": "15:00"},
    ]))

    assert schedule_agrees(course, offering("알고리즘및실습", schedule="화 13:00~15:00")) is False


def test_강좌_시간표가_비면_확인_불가다():
    # 카탈로그 2,531행 중 128행이 시간표가 없다. 확인 못 한 것을 어긋난 것으로
    # 세면 멀쩡한 강좌가 후보에서 빠진다.
    (course,) = parse_courses(payload())

    assert schedule_agrees(course, offering("알고리즘및실습", schedule="")) is None


def test_캡처에_시간이_없으면_확인_불가다():
    (course,) = parse_courses(payload(slots=[]))

    assert schedule_agrees(course, offering("알고리즘및실습", schedule="화 13:00~15:00")) is None


# ── 후보 좁히기 ─────────────────────────────────────────────

def test_과목명_공백_차이는_무시한다():
    (course,) = parse_courses(payload(name="알고리즘 및 실습"))

    ranked = rank_candidates(course, [offering("알고리즘및실습", schedule="화 13:00~15:00")])

    assert len(ranked) == 1


def test_동명_강좌는_교수와_시간으로_좁힌다():
    (course,) = parse_courses(payload())
    pool = [
        offering("알고리즘및실습", professor="신동규", schedule="화 13:00~15:00", section="001"),
        offering("알고리즘및실습", professor="신동규", schedule="월 09:00~11:00", section="002"),
        offering("알고리즘및실습", professor="다른교수", schedule="화 13:00~15:00", section="003"),
    ]

    ranked = rank_candidates(course, pool)

    assert [o.section for o, _ in ranked] == ["001"]
    assert ranked[0][1] == ["과목명", "교수명", "시간표"]


def test_교수명이_카탈로그와_달라도_후보를_잃지_않는다():
    # 에브리타임에는 강의실만 찍히거나 교수명이 다르게 적히는 경우가 있다.
    # 그 한 축이 어긋났다고 후보를 0으로 만들면 아무것도 제안하지 못한다.
    (course,) = parse_courses(payload(professor="없는교수"))
    pool = [offering("알고리즘및실습", professor="신동규", schedule="화 13:00~15:00")]

    assert len(rank_candidates(course, pool)) == 1


def test_이름이_다르면_후보가_없다():
    (course,) = parse_courses(payload(name="운영체제"))

    assert rank_candidates(course, [offering("알고리즘및실습")]) == []


# ── 자동 등록 판정 ──────────────────────────────────────────

def test_하나로_좁혀지고_시간이_맞으면_자동이다():
    (course,) = parse_courses(payload())

    result = propose(course, [offering("알고리즘및실습", professor="신동규",
                                       schedule="화 13:00~15:00", room="센B202")])

    assert result["auto"] is True
    assert len(result["candidates"]) == 1


def test_후보가_둘이면_자동이_아니다():
    (course,) = parse_courses(payload(professor="", room=""))
    pool = [
        offering("알고리즘및실습", schedule="화 13:00~15:00", section="001"),
        offering("알고리즘및실습", schedule="화 13:00~15:00", section="002"),
    ]

    result = propose(course, pool)

    assert result["auto"] is False
    assert len(result["candidates"]) == 2


def test_이름만으로_하나가_남아도_자동이_아니다():
    # 2026-2학기 카탈로그에서 교과목명만으로 한 행까지 좁혀지는 비율은 33.3%다.
    # 시간표 확인 없이 붙이면 셋 중 둘이 틀린다.
    (course,) = parse_courses(payload(professor="", room="", slots=[]))

    result = propose(course, [offering("알고리즘및실습", schedule="화 13:00~15:00")])

    assert result["auto"] is False
    assert len(result["candidates"]) == 1


def test_카탈로그에_시간이_없는_강좌는_후보가_하나면_자동이다():
    """K-MOOC 같은 온라인 과목은 카탈로그 시간표가 빈 문자열이다(2,531행 중 128행).

    확인할 방법이 없는 것과 확인해 봤더니 틀린 것은 다르다. 전자를 실패로 세면
    그 128행은 영원히 자동 등록될 수 없다.
    """
    (course,) = parse_courses(payload(name="K-MOOC:생성형인공지능입문",
                                      professor="", room="", slots=[]))

    result = propose(course, [offering("K-MOOC:생성형인공지능입문", schedule="")])

    assert result["auto"] is True
    assert result["schedule_checked"] is None  # 확인한 게 아니라 확인할 수 없었던 것


def test_시간이_없는_강좌라도_후보가_여럿이면_자동이_아니다():
    """위 예외가 33.3% 함정을 다시 열지 않는 이유 — 후보 1개 조건이 앞에 있다.

    실제 카탈로그의 `인공지능과빅데이터`(16행)·`졸업작품`(5행)이 이 경우다. 시간표가
    없는 128행 중 이름이 유일한 것은 64행뿐이고, 나머지는 여기서 걸린다.
    """
    (course,) = parse_courses(payload(name="인공지능과빅데이터",
                                      professor="", room="", slots=[]))
    pool = [offering("인공지능과빅데이터", schedule="", section="001"),
            offering("인공지능과빅데이터", schedule="", section="002")]

    result = propose(course, pool)

    assert result["auto"] is False
    assert len(result["candidates"]) == 2


def test_시간이_있는_강좌인데_캡처에_시간이_없으면_자동이_아니다():
    """예외는 '카탈로그에 시간이 없을 때'지 '우리가 못 읽었을 때'가 아니다.

    강좌에 시간이 있는데 캡처에서 못 읽었다면 그건 읽기 실패다. 그걸 예외로 봐주면
    모델이 시간을 흘릴 때마다 검증 없이 붙게 된다.
    """
    (course,) = parse_courses(payload(professor="", room="", slots=[]))

    result = propose(course, [offering("알고리즘및실습", schedule="화 13:00~15:00")])

    assert result["auto"] is False


def test_시간표가_어긋나면_시간이_없는_강좌_예외와_섞이지_않는다():
    (course,) = parse_courses(payload())

    result = propose(course, [offering("알고리즘및실습", professor="신동규",
                                       schedule="수 09:00~11:00")])

    assert result["auto"] is False
    assert result["schedule_checked"] is False  # 확인 불가(None)가 아니라 어긋남


def test_후보가_없으면_자동도_후보도_없다():
    (course,) = parse_courses(payload(name="없는과목"))

    result = propose(course, [offering("알고리즘및실습")])

    assert result["auto"] is False
    assert result["candidates"] == []
