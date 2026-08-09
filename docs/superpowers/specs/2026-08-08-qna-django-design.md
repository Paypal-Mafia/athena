# 수업별 Q&A 챗봇 — Django 설계 (v3)

- 작성일: 2026-08-08
- 원본: [이슈 #2](https://github.com/Paypal-Mafia/arnav-server/issues/2) (v2)
- 상태: 설계 확정, 구현 계획 대기

---

## 0. v2에서 바뀐 것

이슈 #2(v2)를 실제 코드·데이터로 검증하면서 나온 수정 사항이다. 각 항목은 §번호로 근거를 단다.

| 항목 | v2 | v3 | 근거 |
|---|---|---|---|
| 시간표 이미지 OCR | Phase 1에 포함 | **범위 밖** | §1.2 — 재사용한다던 파일이 레포에 없다 |
| 수업 표의 시간 필드 | `day`/`start_time`/`end_time` 분리 | **원본 문자열 1칸** | §4.2 — 분리하면 복합키 유일성이 깨진다 |
| User 모델 | `contrib.auth.User` 그대로 | **`AbstractUser` 상속** | §4.1 — Django는 도중 교체가 불가능하다 |
| DB | 미정 | **로컬 SQLite / 배포 Postgres** | §3.2 |
| 인증 | 미정("세션/토큰") | **Django 세션** | §3.1 — 단일 오리진이라 토큰이 불필요하다 |
| 배포 | 열린 질문이었음 | **Railway 서비스 추가** | §3.2 |
| 수강 취소 API | 없음 | **추가** | §5 |

v2의 데이터 주장은 **재검증 결과 전부 사실이었다** (§2).

---

## 1. 배경

### 1.1 무엇을 만드는가

수업을 듣다 궁금한 것을 챗봇에게 물으면 답해주고, 그 질문과 답변이 **수업 단위로 쌓여 같은 수업 수강생이 열람하는** 게시판형 Q&A.

기존 `arnav-server-starter/server/`의 AR 길찾기 챗봇과는 목적이 완전히 다르다. 그쪽은 정해진 인텐트(강의실 위치, 근처 POI)를 function calling으로 처리하고, 이쪽은 인텐트 목록이 없는 자유 질의응답이다.

`arnav`(AR 길찾기) 본 프로젝트가 기한 내 완성되지 못할 경우를 대비한 **백업 프로젝트**다.

### 1.2 기존 코드에서 재사용할 수 있는 것 — 검증 결과

이슈 #2 §5는 "기존 FastAPI `timetable_ocr.py`의 Gemini vision 스키마를 그대로 재사용"한다고 썼으나, **그 파일은 레포에 존재하지 않는다.**

```
server/app/services/  →  dialog.py  nearby.py  nlu.py  nlu_rules.py
                         resolvers.py  session.py  validation.py
```

이슈가 언급한 "룰 기반 폴백 `nlu_fallback.py`"도 실제 파일명은 `nlu_rules.py`다.

즉 **OCR은 처음부터 만들어야 한다.** Gemini vision 프롬프트·스키마 설계, 캡처 화면 편차 대응, 카탈로그 역매칭, 후보 선택 UI가 전부 신규 작업이고 실패율은 미지수다. 백업 프로젝트의 시간 제약에서 이건 감당할 리스크가 아니라고 판단해 **범위에서 제외한다** (§9).

재사용 가능한 것은 `tools/scrape_course_timetable.py`의 엑셀 컬럼 읽기 방식 정도이며, 세션 파싱 로직(`SESSION_RE`/`parse_sessions`)은 §4.2 결정에 따라 **쓰지 않는다.**

### 1.3 기존 챗봇과의 관계

- 코드 의존: **없음**
- 데이터 의존: 임포트 명령이 `arnav-server-starter/data/seed/*.xlsx`를 **읽기만** 한다
- 기존 `server/` 코드, `Dockerfile`, 테스트 11개는 **수정하지 않는다**

---

## 2. 공식 강의시간표 엑셀 — 검증 완료

`arnav-server-starter/data/seed/2026-2강의시간표(한국어)_20260730.xlsx` (314KB)를 직접 열어 확인했다.

| 확인 항목 | 결과 |
|---|---|
| 행 수 | **2,529** |
| 개설학과전공 종류 | **95** |
| `(학수번호, 분반, 개설학과전공)` 중복 | **0건** |

`courses.json`은 대양AI센터 건물 강의실만 필터링한 부분집합이다. 이 기능은 건물과 무관하므로 **전체 95개 학과를 임포트한다.**

학수번호가 여러 학과에 걸쳐 재사용되는 사례가 실재한다 — 예를 들어 `011839`("세종인을위한전공탐색")를 인문사회계열·컴퓨터공학과·건축학과 등 **53개 학과가 공동 사용**한다. 학과를 키에서 빼면 서로 다른 수업의 질문이 한 곳에 섞인다.

### 사용하는 엑셀 컬럼

| 엑셀 컬럼 | 모델 필드 |
|---|---|
| 학수번호 | `course_code` |
| 분반 | `section` |
| 개설학과전공 | `dept` |
| 교과목명 | `name` |
| 메인교수명 | `professor` |
| 요일 및 강의시간 | `schedule` (원본 문자열 그대로 — §4.2) |
| 강의실 | `room` |

---

## 3. 저장소와 배포 구조

### 3.1 디렉토리

기존 레포에 `qna-service/` 하나만 추가한다.

```
arnav-server/
├── Dockerfile                     # 기존 — Railway 서비스 ①(FastAPI). 수정 안 함
├── .dockerignore
│
├── arnav-server-starter/          # 기존 AR 길찾기 챗봇 — 전부 현상 유지
│   ├── server/app/{routers,services}/
│   ├── server/tests/              # 11개
│   ├── data/seed/*.xlsx           # qna-service가 읽기만 함
│   ├── docs/  tools/
│
└── qna-service/                   # 신규
    ├── Dockerfile                 # Railway 서비스 ②(Django)
    ├── manage.py  requirements.txt
    ├── config/                    # settings · urls · wsgi
    ├── accounts/                  # 학번 로그인
    ├── classes/                   # 카탈로그 · 수강등록 · 임포트 명령
    ├── qna/                       # 질문 · 답변 · LLM
    └── frontend/                  # Vite React
```

앱 의존은 한 방향으로만 흐른다: `qna → classes → accounts`.

**별도 레포로 분리하지 않는 이유.** 검토했으나 이득이 없었다. 기존 서비스 재배포 문제는 Watch Paths로 막히고(§3.2), Dockerfile 경로는 `dockerfilePath` 설정으로 해결되며, 반대로 학술제 산출물이 두 레포로 쪼개지고 이슈 트래커가 어긋나는 비용이 발생한다.

**LLM 호출은 `qna/services/answer.py` 한 파일에 가둔다.** 키 부재·호출 실패 분기도 그 안에서 끝나고, 뷰는 결과만 받는다. 답변 방식을 바꿀 때 고칠 파일이 하나로 유지된다.

### 3.2 Railway

기존 서비스는 그대로 두고 **서비스를 하나 추가**한다.

```
서비스 ①  AR 챗봇   Dockerfile        Watch Paths: arnav-server-starter/**
서비스 ②  Q&A       qna-service/Dockerfile   Watch Paths: qna-service/**
```

Railway 공식 문서상 Root Directory와 재배포 트리거는 **별개**다:

> "Setting this means that Railway will only pull down files from that directory" (Root Directory)
>
> "To prevent code changes in one service from triggering a rebuild of other services in your monorepo, you should configure watch paths."

따라서 서비스 ①에도 Watch Paths를 넣어야 Q&A 커밋마다 챗봇이 재배포되지 않는다. 다만 **누락 시 피해는 "동일 코드가 불필요하게 재빌드됨"이지 장애가 아니므로**, 서비스 ② 설정을 우선하고 ①은 여유 있을 때 넣는다.

Dockerfile 경로는 `dockerfilePath`로 지정한다. 하위 디렉토리 지정이 문서에 명시돼 있지 않으므로, 동작하지 않으면 **레포 루트에 `Dockerfile.qna`로 두는 방식으로 대체한다** (문서 예시가 정확히 이 형태다).

**빌드**는 멀티스테이지다.

1. node 스테이지 — `frontend/` 빌드
2. python 스테이지 — 산출물을 `collectstatic`으로 수집, WhiteNoise가 서빙
3. 컨테이너 시작 시 `migrate` 실행

React 산출물을 Django가 함께 내보내므로 **오리진이 하나다.** CORS 설정이 아예 필요 없고, 인증은 **Django 세션 그대로** 쓴다 — 토큰 발급·저장·갱신 코드가 0줄이다. 로컬 개발은 Vite proxy로 `/api`만 `:8000`에 넘긴다.

**DB**는 `dj-database-url`이 `DATABASE_URL`을 읽고, 없으면 로컬 SQLite로 떨어진다. Railway 파일시스템은 재배포 시 초기화되므로 배포 환경은 **Postgres 플러그인**을 붙인다.

**환경변수**

| 이름 | 용도 | 없을 때 |
|---|---|---|
| `DATABASE_URL` | Postgres 접속 | SQLite 파일 |
| `GEMINI_API_KEY` | 답변 생성 | 답변 없이 질문만 저장 (§7) |
| `DJANGO_SECRET_KEY` | 세션 서명 | 로컬 개발용 기본값 |
| `DJANGO_DEBUG` | 디버그 | `False` |
| `DJANGO_ALLOWED_HOSTS` | 호스트 허용 | `localhost` |

---

## 4. 데이터 모델

### 4.1 accounts

```python
class User(AbstractUser):
    name = models.CharField(max_length=30)   # username = 학번
```

이슈 #2는 `contrib.auth.User`를 그대로 쓰자고 했으나, **Django는 프로젝트 시작 후 User 모델 교체가 사실상 불가능하다.** 지금 빈 서브클래스를 두는 비용은 몇 줄이고, 이후 학과·학년 같은 필드를 붙일 때의 마이그레이션 비용을 없앤다. `settings.AUTH_USER_MODEL = "accounts.User"`.

### 4.2 classes

```python
class ClassOffering(models.Model):
    year        = models.IntegerField()
    semester    = models.CharField(max_length=10)    # "2학기"
    course_code = models.CharField(max_length=20)    # 학수번호
    section     = models.CharField(max_length=10)    # 분반
    dept        = models.CharField(max_length=50)    # 개설학과전공
    name        = models.CharField(max_length=100)
    professor   = models.CharField(max_length=50, blank=True)
    schedule    = models.CharField(max_length=100, blank=True)  # 원본 그대로
    room        = models.CharField(max_length=50, blank=True)
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("year", "semester", "course_code", "section", "dept")
        indexes = [models.Index(fields=["course_code", "dept"])]   # 계보 조회용

    def related_offerings(self):
        """같은 과목의 다른 학기 (분반·교수·학기 달라도 동일 과목으로 취급)"""
        return (ClassOffering.objects
                .filter(course_code=self.course_code, dept=self.dept)
                .exclude(id=self.id)
                .order_by("-year", "-semester"))
```

**시간을 원본 문자열로 저장하는 이유.** 실제 데이터는 한 칸에 여러 세션이 들어있다.

```
"화 09:00~10:30, 화 18:00~19:00"    ← 주 2회
"화 목 13:30~15:00"                  ← 두 요일 병기
```

이슈 #2 §6처럼 `day`/`start_time`/`end_time`으로 쪼개려면 세션마다 행을 만들어야 하는데, 그러면 **§2에서 검증한 5필드 유일성이 깨진다** (같은 수업이 여러 행이 되므로).

OCR을 제외했으므로 시간으로 카탈로그를 역매칭할 일이 없어졌다. **시간은 화면 표시용이므로 원본 문자열이면 충분하다.** 세션 파싱 로직도, 별도 세션 테이블도 필요 없다.

```python
class Enrollment(models.Model):
    user           = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    class_offering = models.ForeignKey(ClassOffering, on_delete=models.CASCADE,
                                       related_name="enrollments")
    created_at     = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "class_offering")
```

### 4.3 qna

```python
class Question(models.Model):
    class_offering = models.ForeignKey(ClassOffering, on_delete=models.CASCADE,
                                       related_name="questions")
    author     = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    week       = models.PositiveSmallIntegerField()   # 1~16, 검증은 뷰에서
    content    = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["class_offering", "-created_at"]),
                   models.Index(fields=["class_offering", "week"])]


class Answer(models.Model):
    question   = models.OneToOneField(Question, on_delete=models.CASCADE,
                                      related_name="answer")
    content    = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
```

MVP는 질문당 AI 답변 1개다. "다른 학생이 답변 추가"는 범위 밖(§9).

**주차를 기록하는 이유.** 학기가 달라 날짜가 안 맞아도 **주차가 같으면 진도가 비슷하다.** 지난 학기 질문을 주차로 정렬·필터링해 비교할 수 있게 하는 것이 §6.5의 핵심이다.

---

## 5. API

Django REST Framework. 인증은 세션(`SessionAuthentication`).

| Method | Path | 설명 |
|---|---|---|
| POST | `/api/auth/signup` | `{student_id, password, name}` |
| POST | `/api/auth/login` | `{student_id, password}` |
| POST | `/api/auth/logout` | |
| GET | `/api/classes/search?q=` | 학수번호 또는 과목명 검색 (현재 학기) |
| GET | `/api/classes/mine` | 내가 듣는 수업 |
| POST | `/api/classes/{id}/enroll` | 수강 등록 |
| DELETE | `/api/classes/{id}/enroll` | 수강 취소 |
| GET | `/api/classes/{id}/questions` | 질문 목록, 최신순 페이지네이션 |
| POST | `/api/classes/{id}/questions` | `{content, week}` → 질문 + AI 답변 반환 |
| GET | `/api/classes/{id}/related-offerings` | 같은 과목 다른 학기 |
| GET | `/api/classes/{id}/related-questions?week=` | 지난 학기 질문 (읽기 전용) |
| GET | `/api/questions/{id}` | 질문 상세 |

**접근 권한**

- `questions` 목록·작성: 해당 `ClassOffering`에 `Enrollment`가 있어야 한다
- `related-questions`: **같은 계보(`course_code` + `dept`)의 아무 학기에든** `Enrollment`가 있으면 읽을 수 있다. 지난 학기를 직접 수강하지 않았어도 지금 그 과목을 듣고 있으면 참고할 수 있게 한다는 원래 의도를 그대로 살린다

---

## 6. 데이터 흐름

### 6.1 카탈로그 임포트 (학기당 1회, 관리자)

```
python manage.py import_official_timetable \
  ../arnav-server-starter/data/seed/2026-2강의시간표\(한국어\)_20260730.xlsx \
  --year 2026 --semester 2학기
```

전체 95개 학과 2,529행을 적재한다. **멱등**이다 — 5필드 키로 `update_or_create`하여 여러 번 실행해도 중복이 쌓이지 않고 갱신만 된다. 다음 학기 엑셀이 나오면 `--year`/`--semester`만 바꿔 다시 돌린다.

### 6.2 가입과 수강 등록

과목명 또는 학수번호로 검색 → 후보 목록(학수번호·분반·교수·개설학과 표시)에서 선택 → `Enrollment` 생성. 잘못 고르면 취소할 수 있다.

### 6.3 질문 작성

질문 내용 + **주차**를 받는다. 주차 기본값은 개강일로부터 경과 주를 계산해 채우고, 학생이 수정할 수 있다.

```python
# config/settings.py
CURRENT_SEMESTER = (2026, "2학기")
SEMESTER_START   = {(2026, "2학기"): date(2026, 9, 1)}
```

**"현재 학기"는 설정값 하나로 정의한다.** §5의 `search`·`mine`이 이 값으로 `ClassOffering`을 거르고, 주차 기본값도 여기서 나온다. 날짜로 자동 추론하지 않는다 — 방학 중이나 데모 시점에 어느 학기를 가리켜야 할지가 애매해지고, 그때 고칠 곳이 여러 군데로 흩어지기 때문이다.

`semester` 값은 `"1학기"` / `"2학기"` 두 가지만 쓴다. 계절학기는 다루지 않는다.

학기별 개강일도 코드 상수로 둔다. 학기가 늘면 줄만 추가하면 되는 규모라 테이블로 승격하지 않는다.

### 6.4 AI 답변

§7 참조. 질문 저장 후 **동기로** 답변 생성을 시도하고, 실패해도 질문은 남는다.

### 6.5 지난 학기 열람

수업 Q&A 화면 상단의 "지난 학기 질문 보기"를 펼치면 계보 내 다른 학기 질문이 나온다. **주차 필터**를 걸 수 있고 읽기 전용이다.

---

## 7. AI 답변 로직

기존 `nlu.py`의 function calling 방식은 쓰지 않는다. 인텐트 목록이 정해진 위치 안내와 달리, 이쪽은 자유 질의응답이라 수업 컨텍스트를 프롬프트에 넣고 모델이 직접 답하게 한다.

```python
# qna/services/answer.py
def generate_answer(class_offering, question_text, week):
    """실패·키부재 시 None. 호출부는 None이면 Answer를 만들지 않는다."""
    if not os.environ.get("GEMINI_API_KEY"):
        return None
    prompt = (
        f"'{class_offering.name}' 수업({class_offering.professor} 교수, "
        f"{class_offering.dept} 개설, {week}주차)을 듣는 학생의 질문에 답하세요. "
        f"확실하지 않으면 모른다고 답하고 추측하지 마세요.\n\n"
        f"질문: {question_text}"
    )
    ...  # google-genai SDK, 기존 server 코드와 동일 패턴
```

**룰 기반 폴백은 만들지 않는다.** 위치 안내(`find_room` 등)와 달리 자유 질의응답은 정규식·사전 매칭으로 대체할 방법이 없다. 억지 폴백은 틀린 답을 그럴듯하게 내놓아 오히려 해롭다.

키가 없거나 호출이 실패하면 `Answer`를 만들지 않고 질문만 저장하며, 프론트는 **"답변 준비 중"**으로 표시한다. AI가 죽어도 게시판 기능은 살아있어야 한다.

---

## 8. 프론트엔드

### 화면

| 화면 | 내용 |
|---|---|
| 로그인 / 회원가입 | 학번 + 비밀번호 |
| 수업 등록 | 검색(과목명·학수번호) → 목록에서 선택 |
| 내 수업 (홈) | 로그인 후 첫 화면, 등록된 수업 목록 |
| 수업 Q&A | 질문 목록(최신순) + 입력창(주차 선택). 상단에 "지난 학기 질문 보기" 토글 |

### 디자인 원칙

> **[개정 2026-08-09]** 아래 이슈 §9의 미니멀 원칙은 사용자 결정으로 **genesis-DESIGN.md 디자인 시스템으로 대체**됐다 (목업 아티팩트로 확인 후 승인). 인디고 프라이머리(#6366F1) + 12px 카드 + pill 칩 + 시맨틱 상태 컬러. 구현 지침은 프론트 계획(2026-08-09-qna-frontend.md)의 "디자인 지침" 절이 기준이다. **이슈 §9와 어긋나므로 PR 리뷰에서 팀 합의 필요.** 아래 원문은 기록용으로 남긴다.

이슈 #2 §9 (원문, 대체됨):

- **무의미한 박스·카드 테두리 금지.** 리스트 구분은 1px 디바이더나 여백만으로 한다. 큰 `border-radius` 카드, `box-shadow` 남발 금지
- 색은 무채색 톤 + 포인트 컬러 1개. 그라디언트·이모지 남발 금지
- 시스템 폰트 (`-apple-system, Pretendard` 등)
- 질문/답변은 말풍선 카드보다 정렬 + 여백으로 구분되는 텍스트 중심 레이아웃
- 버튼·입력창도 각지고 단순하게

---

## 9. 에러 처리와 빈 상태

| 상황 | 동작 |
|---|---|
| **AI 답변 실패 / 키 없음** | 질문 저장, `Answer` 없음 → "답변 준비 중" |
| 수강하지 않는 수업의 질문 조회·작성 | 403 |
| 계보에 등록이 없는 사용자의 `related-questions` | 403 |
| 검색 결과 0건 | "찾는 과목이 없어요" 안내 |
| 질문 0건인 수업 | "첫 질문을 남겨보세요" |
| `week`가 1~16 밖 | 400 |
| 이미 가입된 학번 | 400 "이미 가입된 학번입니다" |
| 이미 등록한 수업 재등록 | 400 (unique 제약) |
| 엑셀 재임포트 | 중복 없이 갱신 (멱등) |

AI 답변 실패 처리가 가장 중요하다. **LLM이 무너져도 질문은 남고, 다른 학생이 읽을 수 있고, 나중에 답변만 채우면 된다.**

---

## 10. 테스트

기존 레포가 `pytest`를 쓰므로 `pytest-django`로 맞춘다.

| # | 검증 대상 |
|---|---|
| 1 | 임포트 명령이 2,529건을 적재한다 |
| 2 | 두 번 실행해도 중복이 생기지 않는다 (멱등) |
| 3 | 5필드가 같은 `ClassOffering`을 두 번 만들 수 없다 |
| 4 | **수강하지 않는 수업의 질문 조회가 403이다** |
| 5 | **`GEMINI_API_KEY`가 없어도 질문이 저장된다** (답변만 비어있음) |
| 6 | `related-questions`가 `week`로 필터링된다 |

4번은 남의 수업 데이터가 새는 것을 막고, 5번은 AI 장애 시에도 서비스가 사는 것을 보장한다. 이 둘이 핵심이다.

LLM 호출은 테스트에서 모킹하며, 실제 API를 부르지 않는다.

---

## 11. 마일스톤

| 단계 | 목표 |
|---|---|
| **Phase 0** | Django 셋업, `accounts.User`, 모델·마이그레이션, 임포트 명령 + 2026-2학기 2,529건 적재 |
| **Phase 1** | 검색·수강등록·취소 API, 로그인/회원가입 + 수업 등록 화면 |
| **Phase 2** | 질문/답변 모델·API, LLM 답변 생성, 수업별 Q&A 화면 **(핵심)** |
| **Phase 3** | 지난 학기 열람(계보 + 주차 필터), 디자인 다듬기(§8), 에러·빈 상태, Railway 배포, 데모 리허설 |

Phase 2가 이 프로젝트의 가치 전부다. Phase 0·1은 거기 도달하기 위한 배관이므로 최소한으로 끝낸다.

---

## 12. 범위 밖

명시적으로 만들지 않는 것들.

- **시간표 이미지 OCR** — §1.2. 나중에 붙일 때는 `POST /api/classes/{id}/enroll`을 그대로 재사용하고 그 앞단에 매칭 단계만 얹는다
- **다른 학생이 답변 달기** — 지금은 "답변 준비 중" 상태로만 둔다
- 질문 수정·삭제, 좋아요·정렬, 알림
- 기존 FastAPI 챗봇과의 기능 연동
- 관리자 화면 커스터마이징 (Django admin 기본값으로 충분)
- **수강 사실 검증** — 등록은 자기신고제다(학사 시스템 연동 없음). 데모 범위에서 수용하고, 등록 가능 대상을 현재 학기로 제한하는 것으로 과거 학기 열람 우회만 막는다

---

## 13. 열린 질문

1. **`dockerfilePath`가 하위 디렉토리를 지원하는가** — Railway 문서에 명시가 없다. Phase 3 배포 시 확인하고, 안 되면 레포 루트 `Dockerfile.qna`로 대체한다 (§3.2)
2. **서비스 ① Watch Paths를 언제 넣을 것인가** — 누락 시 피해가 낭비 수준이라 급하지 않다. Phase 3에서 팀과 함께 넣는다
3. **2026-2학기 개강일** — `SEMESTER_START`에 넣을 실제 날짜를 학사일정에서 확인해야 한다. 현재 `9월 1일`은 임시값이다
