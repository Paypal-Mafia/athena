"""학사일정 파서.

네트워크를 타지 않는다. `fetch_html`이 유일한 바깥 접점이고 여기서는 부르지 않는다 —
테스트가 남의 서버를 두드리면 CI가 학교 홈페이지에 부하가 된다.

픽스처는 2026-08-11에 실제로 받은 페이지에서 구조만 그대로 옮긴 것이다.
"""
import pytest

from classes.services import academic_calendar

# 실제 페이지의 마크업 형태. 공백·줄바꿈이 지저분한 것도 원본 그대로다.
HTML = """
<div class="b-month-wrap">
  <div class="b-month-title"><p>

    9월
  </p></div>
  <div class="b-schedule-list">
      <div class="b-schedule-item">
        <div class="b-schedule-date notranslate" translate="no">

            09.01
        </div>
        <div class="b-schedule-content">2학기 개강</div>
      </div>
      <div class="b-schedule-item">
        <div class="b-schedule-date notranslate" translate="no">
            09.02 ~ 09.07
        </div>
        <div class="b-schedule-content">수강신청과목 확인 및 변경</div>
      </div>
  </div>
</div>
<div class="b-month-wrap">
  <div class="b-month-title"><p>10월</p></div>
  <div class="b-schedule-list">
      <div class="b-schedule-item">
        <div class="b-schedule-date notranslate" translate="no">10.20 ~ 10.26</div>
        <div class="b-schedule-content">2학기 중간고사</div>
      </div>
  </div>
</div>
"""


def test_날짜와_일정을_읽는다():
    events = academic_calendar.parse_calendar(HTML, 2026)

    assert events[0] == {"start": "2026-09-01", "end": "2026-09-01", "title": "2학기 개강"}


def test_기간은_시작과_끝이_다르다():
    events = academic_calendar.parse_calendar(HTML, 2026)

    assert events[1] == {"start": "2026-09-02", "end": "2026-09-07",
                         "title": "수강신청과목 확인 및 변경"}


def test_하루짜리는_시작과_끝이_같다():
    """쓰는 쪽에서 분기하지 않게 한 모양으로 맞춘다."""
    (first, *_) = academic_calendar.parse_calendar(HTML, 2026)

    assert first["start"] == first["end"]


def test_여러_달을_모두_읽는다():
    events = academic_calendar.parse_calendar(HTML, 2026)

    assert [e["title"] for e in events] == [
        "2학기 개강", "수강신청과목 확인 및 변경", "2학기 중간고사",
    ]


def test_연도는_받은_값을_쓴다():
    events = academic_calendar.parse_calendar(HTML, 2027)

    assert events[0]["start"].startswith("2027-")


def test_날짜를_못_읽으면_크게_터뜨린다():
    """조용히 건너뛰면 빠진 것이 하필 시험 날짜여도 목록이 그럴듯해 보인다."""
    broken = HTML.replace("09.01", "미정")

    with pytest.raises(ValueError):
        academic_calendar.parse_calendar(broken, 2026)


def test_일정이_없는_페이지는_빈_목록():
    assert academic_calendar.parse_calendar("<html><body>준비 중</body></html>", 2026) == []


# ── 보관과 읽기 ─────────────────────────────────────────────

def test_보관하고_다시_읽는다(tmp_path, monkeypatch):
    monkeypatch.setattr(academic_calendar, "DATA_DIR", tmp_path)
    events = academic_calendar.parse_calendar(HTML, 2026)

    academic_calendar.save(2026, events, fetched_at="2026-08-11T02:00:00")

    assert academic_calendar.load(2026) == events


def test_보관본이_없으면_빈_목록(tmp_path, monkeypatch):
    """자료가 없다고 서비스가 죽지는 않는다."""
    monkeypatch.setattr(academic_calendar, "DATA_DIR", tmp_path)

    assert academic_calendar.load(1999) == []


# ── 질문 판정 ───────────────────────────────────────────────

@pytest.mark.parametrize("question", [
    "이번 학기 중간고사 언제인가요?",
    "수강신청 정정 기간이 언제까지죠",
    "개강일이 며칠이에요?",
])
def test_학사일정_질문을_알아본다(question):
    assert academic_calendar.looks_like_calendar_question(question) is True


@pytest.mark.parametrize("question", [
    "힙 정렬의 시간복잡도는?",
    "우선순위 큐를 무순리스트로 구현하면 왜 O(n)인가요",
])
def test_강의_질문은_학사일정이_아니다(question):
    # 이 판정이 헐거우면 강의 질문이 학사일정 경로로 새어 근거 없는 답이 된다.
    assert academic_calendar.looks_like_calendar_question(question) is False
