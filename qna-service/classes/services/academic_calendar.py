"""세종대 학사일정을 읽어 온다 — 개강·시험·수강신청 날짜.

## 왜 크롤링인가 (API를 먼저 찾아봤다)

- 나이스(NEIS) 교육정보 개방 포털의 "학사일정" Open API는 **초·중·고 전용**이다.
  대학은 대상이 아니다.
- 공공데이터포털의 한국대학교육협의회 API는 **학과 정보**까지고 학사일정은 없다.
- 세종대 자체 공개 API는 확인되지 않았다.

그래서 공개된 학사일정 페이지를 읽는 것이 남은 유일한 길이다.
`https://www.sejong.ac.kr/kor/academics/academic-calendar.do`

## 남의 서버를 두드리는 일에 대한 사실 (2026-08-11 실측)

`sejong.ac.kr/robots.txt`를 직접 받아 확인했다.

- 모든 user-agent에 **`Crawl-delay: 10`**
- **ClaudeBot·GPTBot 등 AI 크롤러는 `Disallow: /` 로 전면 차단**되어 있다
- 학사일정 경로(`/kor/academics/`)는 일반 user-agent(`*`)의 Disallow 목록에 없다

즉 "하루 한 번, 사람이 쓰라고 공개한 페이지 한 장을 읽는다"는 우리 용도는 `*` 규칙
안에 있지만, **AI 에이전트로 식별되는 접근은 명시적으로 거절돼 있다.** 이 경계는
기술 문제가 아니라 사람이 판단할 문제라, 이 모듈은 **자동 스케줄을 스스로 켜지
않는다.** 관리 명령으로만 돈다(`manage.py sync_academic_calendar`).

## 이 데이터가 절대 가면 안 되는 곳

**강의자료(`ClassMaterial.pages`)나 프롬프트의 `=== 강의자료 ===` 블록에 섞으면
안 된다.** `locate_evidence`는 "이 인용문이 내가 받은 텍스트 안에 있는가"만 보고
그 텍스트의 출처를 묻지 않는다. 학사일정을 자료처럼 실으면 모델이 거기서 인용하고
검증기가 통과시킨다 — **근거 성립률은 100%인 채로 "강의자료에 근거한다"는 주장만
거짓이 된다.** 우리 잣대가 원리적으로 못 잡는 유일한 오염이다.

그래서 이 모듈은 순수하게 데이터만 만든다. 답변 경로에 붙이는 일은 별도 단계이고,
붙일 때는 `Answer.Source`에 세 번째 값을 만들어 화면에서도 자료 근거와 구분해야
한다(D-28~D-31이 웹 검색에 세워 둔 벽을 그대로 상속받는다).

## 의존성

새 패키지를 쓰지 않는다. `bs4`·`requests` 없이 표준 라이브러리(`urllib`, `re`)로
끝낸다 — 페이지 구조가 `b-schedule-item` 한 덩어리로 규칙적이라 파서를 들일 값이
없고, 배포 이미지에 패키지를 늘리지 않는 편이 되돌리기 싸다.
"""
import json
import re
from html import unescape
from pathlib import Path

CALENDAR_URL = "https://www.sejong.ac.kr/kor/academics/academic-calendar.do"

# robots.txt가 모든 user-agent에 요구하는 간격. 우리는 하루 한 번이라 여유롭게 지킨다.
CRAWL_DELAY_SECONDS = 10

# 학교 서버 쪽에서 누가 두드리는지 알아볼 수 있어야 한다. 봇인 척 숨기지 않는다.
USER_AGENT = ("qna-service academic-calendar sync "
              "(Sejong Univ. student project; 1 request/day)")

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# <div class="b-schedule-item"> 안의 날짜 칸과 내용 칸. 클래스 속성 순서가 바뀌어도
# 걸리도록 태그 사이를 느슨하게 둔다.
_ITEM = re.compile(
    r'<div[^>]*class="[^"]*b-schedule-date[^"]*"[^>]*>(?P<date>.*?)</div>\s*'
    r'<div[^>]*class="[^"]*b-schedule-content[^"]*"[^>]*>(?P<title>.*?)</div>',
    re.S,
)
_TAGS = re.compile(r"<[^>]+>")
_DATE = re.compile(r"(\d{1,2})\.(\d{1,2})")


def _text(fragment):
    return " ".join(unescape(_TAGS.sub(" ", fragment)).split())


def parse_calendar(html, year):
    """[{"start", "end", "title"}] — 날짜는 "YYYY-MM-DD".

    한 줄이 "09.01" 하나일 수도 "09.02 ~ 09.07" 범위일 수도 있다. 범위가 아니면
    start와 end가 같다 — 쓰는 쪽에서 분기하지 않게 한 모양으로 맞춘다.

    날짜를 못 읽은 줄은 **버리지 않고 예외를 낸다.** 학사일정은 조용히 몇 줄
    빠져도 목록이 그럴듯해 보이는데, 빠진 것이 하필 시험 날짜면 답이 틀린다.
    """
    events = []
    for match in _ITEM.finditer(html):
        title = _text(match.group("title"))
        raw_date = _text(match.group("date"))
        if not title:
            continue

        found = _DATE.findall(raw_date)
        if not found:
            raise ValueError(f"날짜를 읽을 수 없습니다: {raw_date!r} ({title})")

        start = _iso(year, found[0])
        end = _iso(year, found[-1])
        events.append({"start": start, "end": end, "title": title})
    return events


def _iso(year, pair):
    month, day = pair
    return f"{year:04d}-{int(month):02d}-{int(day):02d}"


def fetch_html(url=CALENDAR_URL, timeout=20):
    """학사일정 페이지 원문. 네트워크와 닿는 유일한 지점 = 테스트 seam."""
    from urllib.request import Request, urlopen

    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=timeout) as response:   # noqa: S310 (고정 URL)
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace")


def path_for(year):
    return DATA_DIR / f"academic-calendar-{year}.json"


def load(year):
    """보관된 학사일정. 없으면 빈 목록 — 없다고 서비스가 죽지는 않는다."""
    path = path_for(year)
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))["events"]


def save(year, events, source_url=CALENDAR_URL, fetched_at=""):
    path = path_for(year)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"year": year, "source": source_url, "fetched_at": fetched_at,
                    "events": events}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return path


# 질문이 학사일정에 관한 것인지 판정하는 데 쓸 표식. 답변 경로에 붙이는 단계에서
# 쓰려고 여기 둔다 — 판정 자체는 결정적이어야 하므로 모델에게 묻지 않는다.
CALENDAR_HINTS = (
    "학사일정", "개강", "종강", "중간고사", "기말고사", "시험 기간", "시험기간",
    "수강신청", "수강 신청", "정정", "철회", "계절학기", "방학", "성적", "졸업",
)


def looks_like_calendar_question(text):
    """이 질문이 학사일정을 묻고 있는가. 표식 하나라도 있으면 참."""
    lowered = (text or "")
    return any(hint in lowered for hint in CALENDAR_HINTS)
