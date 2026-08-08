# 수업별 Q&A 챗봇 — 백엔드 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 학번 로그인·수업 등록·수업별 Q&A(AI 답변 포함)·지난 학기 열람을 제공하는 Django REST API를 완성한다.

**Architecture:** `qna-service/`에 Django 프로젝트를 새로 만들고 앱 4개(`config`/`accounts`/`classes`/`qna`)로 나눈다. 의존은 `qna → classes → accounts` 한 방향으로만 흐른다. LLM 호출은 `qna/services/answer.py` 한 파일에 격리해서, 키가 없거나 실패해도 질문 저장 경로가 죽지 않게 한다. 기존 `arnav-server-starter/`(FastAPI AR 챗봇)는 한 줄도 건드리지 않고, 시드 엑셀만 읽는다.

**Tech Stack:** Python 3.11 / Django 5 / Django REST Framework / pytest + pytest-django / openpyxl / google-genai / dj-database-url (로컬 SQLite, 배포 Postgres)

**설계 문서:** [docs/superpowers/specs/2026-08-08-qna-django-design.md](../specs/2026-08-08-qna-django-design.md)

**이 계획의 범위:** 설계 문서 §11의 Phase 0~2 백엔드 전부 + Phase 3의 계보 열람 API.
**범위 밖(별도 계획):** React 프론트엔드 4개 화면, Dockerfile 멀티스테이지, Railway 배포. 백엔드 완료 후 `2026-08-08-qna-frontend.md`로 작성한다.

---

## Global Constraints

- 작업 디렉토리는 항상 `qna-service/`다. 명령은 모두 거기서 실행한다.
- **`arnav-server-starter/` 아래 파일을 생성·수정·삭제하지 않는다.** 시드 엑셀은 읽기 전용이다.
- Python 3.11, Django 5.x.
- 수업 복합키는 `(year, semester, course_code, section, dept)` 5필드다. 어떤 이유로도 필드를 빼지 않는다.
- `semester` 값은 `"1학기"` / `"2학기"` 두 가지만 쓴다. 계절학기는 다루지 않는다.
- 시간 정보는 엑셀 원본 문자열 그대로 `schedule` 한 필드에 넣는다. **요일·시작·종료로 쪼개지 않는다** (쪼개면 5필드 유일성이 깨진다).
- `week`는 1~16 정수다.
- `CURRENT_SEMESTER = (2026, "2학기")` — "현재 학기"는 이 설정값 하나로만 정의한다. 날짜로 추론하지 않는다.
- LLM 호출은 `qna/services/answer.py` 밖에서 하지 않는다. 테스트에서 실제 API를 부르지 않는다.
- 커밋 메시지는 `feat(scope) : 한국어 제목` 형식이다 (콜론 앞에 공백).
- 모든 커밋에 다음 트레일러를 붙인다:
  ```
  Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>
  ```

### 엑셀 컬럼 — 실측값 (추측 금지)

`arnav-server-starter/data/seed/2026-2강의시간표(한국어)_20260730.xlsx`, 2,529행 / 95개 학과.

| 헤더 문자열 | 모델 필드 | 타입 | 결측 | 최대 길이 |
|---|---|---|---|---|
| `개설학과전공` | `dept` | str | 0 | 26 |
| `학수번호` | `course_code` | str | 0 | 6 |
| `분반` | `section` | str | 0 | 3 |
| `교과목명` | `name` | str | 0 | 72 |
| `요일 및 강의시간` | `schedule` | str | 128 | 30 |
| `강의실` | `room` | str | 400 | 18 |
| `메인\n교수명` | `professor` | str | 139 | 37 |

**교수 컬럼 헤더에는 줄바꿈이 들어있다** (`"메인\n교수명"`). 리터럴로 찾으면 `KeyError`가 난다. 반드시 `"교수" in header_name`으로 찾는다.

샘플 행: `학수번호=011839 / 분반=001 / 개설학과전공=인문사회계열 / 교과목명=세종인을위한전공탐색 / 요일 및 강의시간=화 18:00~19:00 / 강의실=집408 / 교수=김효숙`

`schedule` 최대값 예시: `"월 09:00~11:00, 화 목 09:00~10:30"`

---

## File Structure

```
qna-service/
├── manage.py                  Django 진입점
├── requirements.txt           런타임 + 개발 의존성
├── pytest.ini                 pytest-django 설정
├── .env.example               환경변수 견본
├── .gitignore                 db.sqlite3 / .env / __pycache__
│
├── config/
│   ├── settings.py            설정 전부 (DB·인증·CURRENT_SEMESTER·SEMESTER_START)
│   ├── urls.py                /api/ 라우팅 루트
│   └── wsgi.py
│
├── accounts/                  학번 로그인만 책임진다
│   ├── models.py              User(AbstractUser)
│   ├── serializers.py         SignupSerializer · LoginSerializer
│   ├── views.py               SignupView · LoginView · LogoutView
│   ├── urls.py
│   └── tests/test_user_model.py · tests/test_auth_api.py
│
├── classes/                   카탈로그와 수강등록만 책임진다
│   ├── models.py              ClassOffering · Enrollment
│   ├── serializers.py         ClassOfferingSerializer
│   ├── views.py               search · mine · enroll(POST/DELETE) · related_offerings
│   ├── urls.py
│   ├── management/commands/import_official_timetable.py
│   └── tests/test_class_offering.py · tests/test_import.py · tests/test_enrollment_api.py
│
├── qna/                       질문·답변만 책임진다
│   ├── models.py              Question · Answer
│   ├── serializers.py         QuestionSerializer · QuestionCreateSerializer
│   ├── permissions.py         IsEnrolled · IsEnrolledInLineage
│   ├── services/answer.py     LLM 호출 격리 지점
│   ├── views.py               질문 목록·작성 · related_questions
│   ├── urls.py
│   └── tests/test_answer_service.py · tests/test_question_api.py · tests/test_lineage_api.py
│
└── conftest.py                공용 픽스처 (user · offering · enrollment · api client)
```

**왜 이렇게 나누는가.** 각 앱은 자기 도메인 모델과 그 모델을 다루는 뷰만 갖는다. `qna`는 `classes`의 모델을 읽지만 `classes`는 `qna`를 모르므로, 나중에 Q&A를 들어내도 카탈로그는 그대로 선다. `answer.py`를 별도 파일로 빼는 이유는 LLM 교체·모킹 지점을 한 곳으로 고정하기 위해서다 — 뷰는 "답변 문자열 또는 `None`"만 받는다.

---

## Task 1: 프로젝트 골격과 User 모델

Django 프로젝트를 세우고, 되돌릴 수 없는 결정인 커스텀 User 모델을 **첫 마이그레이션에** 넣는다. 설정·pytest 배선은 이 태스크의 산출물이 동작하는 데 필요하므로 함께 묶는다.

**Files:**
- Create: `qna-service/requirements.txt`
- Create: `qna-service/pytest.ini`
- Create: `qna-service/.env.example`
- Create: `qna-service/.gitignore`
- Create: `qna-service/manage.py`
- Create: `qna-service/config/__init__.py`, `config/settings.py`, `config/urls.py`, `config/wsgi.py`
- Create: `qna-service/accounts/__init__.py`, `accounts/models.py`, `accounts/admin.py`, `accounts/apps.py`
- Create: `qna-service/accounts/migrations/__init__.py`
- Test: `qna-service/accounts/tests/__init__.py`, `accounts/tests/test_user_model.py`

**Interfaces:**
- Consumes: 없음 (첫 태스크)
- Produces:
  - `accounts.models.User(AbstractUser)` — 필드 `username`(=학번, str), `name`(str, max 30)
  - `settings.AUTH_USER_MODEL == "accounts.User"`
  - `settings.CURRENT_SEMESTER: tuple[int, str]` = `(2026, "2학기")`
  - `settings.SEMESTER_START: dict[tuple[int, str], datetime.date]`
  - pytest 실행 시 `DJANGO_SETTINGS_MODULE=config.settings`가 자동 적용됨

- [ ] **Step 1: 의존성 파일 작성**

`qna-service/requirements.txt`:

```
Django>=5.0,<6.0
djangorestframework>=3.15
dj-database-url>=2.1
python-dotenv>=1.0
openpyxl>=3.1
google-genai>=1.0
psycopg[binary]>=3.1
gunicorn>=22.0
whitenoise>=6.6
# Windows에는 IANA 타임존 DB가 없어서 TIME_ZONE="Asia/Seoul"이 import 시점에 죽는다.
# 리눅스(Docker/Railway)에선 불필요.
tzdata; sys_platform == 'win32'

# dev
pytest>=8.0
pytest-django>=4.8
```

- [ ] **Step 2: 의존성 설치**

Run: `cd qna-service && python -m pip install -r requirements.txt`
Expected: 전부 설치 성공. `python -c "import django; print(django.get_version())"` 가 `5.x`를 출력.

- [ ] **Step 3: 설정 파일 작성**

`qna-service/config/settings.py`:

```python
import os
from datetime import date
from pathlib import Path

import dj_database_url
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key")
DEBUG = os.environ.get("DJANGO_DEBUG", "False") == "True"
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "accounts",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]

DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=600,
    )
}

AUTH_USER_MODEL = "accounts.User"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
}

# "현재 학기"는 이 값 하나로만 정의한다. 날짜로 추론하지 않는다.
CURRENT_SEMESTER = (2026, "2학기")
SEMESTER_START = {(2026, "2학기"): date(2026, 9, 1)}

LANGUAGE_CODE = "ko-kr"
TIME_ZONE = "Asia/Seoul"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
```

`qna-service/config/urls.py`:

```python
from django.contrib import admin
from django.urls import path

urlpatterns = [
    path("admin/", admin.site.urls),
]
```

`qna-service/config/wsgi.py`:

```python
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
application = get_wsgi_application()
```

`qna-service/config/__init__.py`: 빈 파일.

- [ ] **Step 4: manage.py와 부수 파일 작성**

`qna-service/manage.py`:

```python
#!/usr/bin/env python
import os
import sys


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    from django.core.management import execute_from_command_line
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
```

`qna-service/pytest.ini`:

```ini
[pytest]
DJANGO_SETTINGS_MODULE = config.settings
python_files = test_*.py
norecursedirs = frontend node_modules staticfiles .git
```

> `testpaths`로 앱 목록을 고정하지 않는다. Task 1 시점에는 `classes`/`qna` 디렉토리가 없어서 pytest가 "file or directory not found"로 죽는다.

`qna-service/.env.example`:

```
# 이 파일을 .env로 복사하고 값을 채운다. config/settings.py가 시작 시 자동 로드한다.
DJANGO_SECRET_KEY=
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1

# 없으면 답변 없이 질문만 저장된다 (프론트에 "답변 준비 중" 표시)
GEMINI_API_KEY=
QNA_MODEL=gemini-3.1-flash-lite

# 없으면 로컬 SQLite 파일을 쓴다. Railway가 Postgres 주소를 자동 주입한다.
DATABASE_URL=
```

`qna-service/.gitignore`:

```
db.sqlite3
.env
__pycache__/
*.py[cod]
staticfiles/
.pytest_cache/
```

- [ ] **Step 5: 실패하는 테스트 작성**

`qna-service/accounts/tests/__init__.py`: 빈 파일.

`qna-service/accounts/tests/test_user_model.py`:

```python
import pytest
from django.contrib.auth import get_user_model


def test_auth_user_model_points_to_accounts(settings):
    assert settings.AUTH_USER_MODEL == "accounts.User"


def test_current_semester_is_a_single_setting(settings):
    assert settings.CURRENT_SEMESTER == (2026, "2학기")
    assert settings.CURRENT_SEMESTER in settings.SEMESTER_START


@pytest.mark.django_db
def test_user_uses_student_id_as_username():
    User = get_user_model()
    user = User.objects.create_user(username="20211234", password="pw1234", name="서현정")

    assert user.username == "20211234"
    assert user.name == "서현정"
    assert user.check_password("pw1234")
```

- [ ] **Step 6: 테스트가 실패하는지 확인**

Run: `cd qna-service && python -m pytest accounts -v`
Expected: FAIL — Django가 `accounts` 앱을 불러오지 못한다 (`ModuleNotFoundError: No module named 'accounts.models'` 또는 `accounts` 앱 로드 실패). `settings.py`의 `INSTALLED_APPS`에는 이미 `"accounts"`가 있는데 모듈이 없기 때문이다.

- [ ] **Step 7: accounts 앱 최소 구현**

`qna-service/accounts/__init__.py`: 빈 파일.
`qna-service/accounts/migrations/__init__.py`: 빈 파일.

`qna-service/accounts/apps.py`:

```python
from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"
```

`qna-service/accounts/models.py`:

```python
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """username에 학번이 들어간다.

    Django는 프로젝트 시작 후 User 모델 교체가 사실상 불가능하므로,
    지금 당장 추가 필드가 name 하나뿐이어도 AbstractUser를 상속해둔다.
    """

    name = models.CharField("이름", max_length=30)

    def __str__(self):
        return f"{self.username} {self.name}"
```

`qna-service/accounts/admin.py`:

```python
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User

admin.site.register(User, UserAdmin)
```

- [ ] **Step 8: 마이그레이션 생성**

Run: `cd qna-service && python manage.py makemigrations accounts`
Expected: `accounts/migrations/0001_initial.py` 생성됨. 출력에 `Create model User`가 보인다.

- [ ] **Step 9: 테스트가 통과하는지 확인**

Run: `cd qna-service && python -m pytest accounts -v`
Expected: 3 passed

- [ ] **Step 10: 커밋**

```bash
git add qna-service
git commit -m "feat(qna) : Django 프로젝트 골격과 학번 기반 User 모델

Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

## Task 2: ClassOffering 모델과 5필드 유일성

카탈로그 모델을 만든다. 이 태스크의 핵심은 **5필드 복합키가 DB 수준에서 강제되는지**와 **계보 조회가 학수번호+학과로만 묶이는지**다.

**Files:**
- Create: `qna-service/classes/__init__.py`, `classes/apps.py`, `classes/models.py`, `classes/admin.py`
- Create: `qna-service/classes/migrations/__init__.py`
- Modify: `qna-service/config/settings.py` (INSTALLED_APPS에 `"classes"` 추가)
- Create: `qna-service/conftest.py`
- Test: `qna-service/classes/tests/__init__.py`, `classes/tests/test_class_offering.py`

**Interfaces:**
- Consumes: `settings.AUTH_USER_MODEL` (Task 1)
- Produces:
  - `classes.models.ClassOffering` — 필드 `year:int`, `semester:str`, `course_code:str`, `section:str`, `dept:str`, `name:str`, `professor:str`, `schedule:str`, `room:str`, `created_at`
  - `ClassOffering.related_offerings() -> QuerySet[ClassOffering]`
  - `conftest.py` 픽스처: `offering(db)` → `ClassOffering` 1건, `user(db)` → `User` 1건

- [ ] **Step 1: 실패하는 테스트 작성**

`qna-service/classes/tests/__init__.py`: 빈 파일.

`qna-service/conftest.py`:

```python
import pytest
from django.contrib.auth import get_user_model


@pytest.fixture
def user(db):
    return get_user_model().objects.create_user(
        username="20211234", password="pw1234", name="서현정"
    )


@pytest.fixture
def other_user(db):
    return get_user_model().objects.create_user(
        username="20219999", password="pw1234", name="최성재"
    )


@pytest.fixture
def offering(db):
    from classes.models import ClassOffering

    return ClassOffering.objects.create(
        year=2026, semester="2학기", course_code="011839", section="001",
        dept="컴퓨터공학과", name="세종인을위한전공탐색",
        professor="김효숙", schedule="화 18:00~19:00", room="집408",
    )
```

`qna-service/classes/tests/test_class_offering.py`:

```python
import pytest
from django.db import IntegrityError

from classes.models import ClassOffering


@pytest.mark.django_db
def test_same_five_field_key_is_rejected(offering):
    """(연도, 학기, 학수번호, 분반, 개설학과) 5필드가 같으면 두 번 못 넣는다."""
    with pytest.raises(IntegrityError):
        ClassOffering.objects.create(
            year=2026, semester="2학기", course_code="011839", section="001",
            dept="컴퓨터공학과", name="같은 수업 중복 시도",
        )


@pytest.mark.django_db
def test_same_course_code_in_another_dept_is_allowed(offering):
    """학수번호 011839는 53개 학과가 공동 사용한다. 학과가 다르면 별개 수업이다."""
    other = ClassOffering.objects.create(
        year=2026, semester="2학기", course_code="011839", section="001",
        dept="건축학과", name="세종인을위한전공탐색",
    )

    assert ClassOffering.objects.filter(course_code="011839").count() == 2
    assert other.dept != offering.dept


@pytest.mark.django_db
def test_related_offerings_matches_course_code_and_dept(offering):
    """계보는 학수번호+학과로 묶인다. 연도·학기·분반·교수가 달라도 같은 과목이다."""
    last_year = ClassOffering.objects.create(
        year=2025, semester="2학기", course_code="011839", section="003",
        dept="컴퓨터공학과", name="세종인을위한전공탐색", professor="다른교수",
    )
    another_dept = ClassOffering.objects.create(
        year=2025, semester="2학기", course_code="011839", section="001",
        dept="건축학과", name="세종인을위한전공탐색",
    )

    related = list(offering.related_offerings())

    assert last_year in related
    assert another_dept not in related
    assert offering not in related


@pytest.mark.django_db
def test_related_offerings_is_newest_first(offering):
    old = ClassOffering.objects.create(
        year=2024, semester="1학기", course_code="011839", section="001",
        dept="컴퓨터공학과", name="세종인을위한전공탐색",
    )
    mid = ClassOffering.objects.create(
        year=2025, semester="2학기", course_code="011839", section="001",
        dept="컴퓨터공학과", name="세종인을위한전공탐색",
    )

    assert list(offering.related_offerings()) == [mid, old]
```

- [ ] **Step 2: 테스트가 실패하는지 확인**

Run: `cd qna-service && python -m pytest classes -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'classes'`

- [ ] **Step 3: 모델 구현**

`qna-service/classes/__init__.py`, `classes/migrations/__init__.py`: 빈 파일.

`qna-service/classes/apps.py`:

```python
from django.apps import AppConfig


class ClassesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "classes"
```

`qna-service/classes/models.py`:

```python
from django.conf import settings
from django.db import models

SEMESTER_CHOICES = [("1학기", "1학기"), ("2학기", "2학기")]


class ClassOffering(models.Model):
    """한 학기에 개설된 강좌 하나.

    공식 강의시간표 엑셀을 그대로 적재한다. 학수번호 하나를 여러 학과가
    공동 사용하는 경우가 실재하므로(011839를 53개 학과가 사용), 학과를
    키에서 빼면 서로 다른 수업의 질문이 한 곳에 섞인다.
    """

    year = models.IntegerField("연도")
    semester = models.CharField("학기", max_length=10, choices=SEMESTER_CHOICES)
    course_code = models.CharField("학수번호", max_length=20)
    section = models.CharField("분반", max_length=10)
    dept = models.CharField("개설학과전공", max_length=50)

    name = models.CharField("교과목명", max_length=100)
    professor = models.CharField("메인교수명", max_length=50, blank=True)
    # 엑셀 원본 문자열 그대로. "월 09:00~11:00, 화 목 09:00~10:30" 같은 값이 들어온다.
    # 요일 단위로 쪼개면 한 강좌가 여러 행이 되어 아래 5필드 유일성이 깨진다.
    schedule = models.CharField("요일 및 강의시간", max_length=100, blank=True)
    room = models.CharField("강의실", max_length=50, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "개설강좌"
        constraints = [
            models.UniqueConstraint(
                fields=["year", "semester", "course_code", "section", "dept"],
                name="uniq_class_offering_key",
            )
        ]
        indexes = [models.Index(fields=["course_code", "dept"])]

    def __str__(self):
        return f"{self.year}-{self.semester} {self.name}({self.course_code}-{self.section} {self.dept})"

    def related_offerings(self):
        """같은 과목의 다른 학기. 분반·교수·학기가 달라도 동일 과목으로 취급한다."""
        return (ClassOffering.objects
                .filter(course_code=self.course_code, dept=self.dept)
                .exclude(id=self.id)
                .order_by("-year", "-semester"))
```

`qna-service/classes/admin.py`:

```python
from django.contrib import admin

from .models import ClassOffering


@admin.register(ClassOffering)
class ClassOfferingAdmin(admin.ModelAdmin):
    list_display = ("year", "semester", "course_code", "section", "dept", "name", "professor")
    search_fields = ("course_code", "name", "dept", "professor")
    list_filter = ("year", "semester")
```

- [ ] **Step 4: INSTALLED_APPS에 등록**

`qna-service/config/settings.py`의 `INSTALLED_APPS` 리스트에서 `"accounts",` 다음 줄에 추가:

```python
    "accounts",
    "classes",
```

- [ ] **Step 5: 마이그레이션 생성**

Run: `cd qna-service && python manage.py makemigrations classes`
Expected: `classes/migrations/0001_initial.py` 생성. 출력에 `Create model ClassOffering`과 `Create constraint uniq_class_offering_key`가 보인다.

- [ ] **Step 6: 테스트가 통과하는지 확인**

Run: `cd qna-service && python -m pytest classes -v`
Expected: 4 passed

- [ ] **Step 7: 커밋**

```bash
git add qna-service
git commit -m "feat(qna) : ClassOffering 모델과 5필드 복합키 제약

학수번호는 53개 학과가 공동 사용하므로 학과를 키에 넣는다.
시간은 엑셀 원본 문자열 1필드 — 쪼개면 유일성이 깨진다.

Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

## Task 3: 공식 강의시간표 임포트 명령

엑셀 2,529행을 적재하는 관리 명령. **멱등**이어야 한다 — 여러 번 돌려도 중복이 쌓이지 않고 갱신만 된다.

**Files:**
- Create: `qna-service/classes/management/__init__.py`, `classes/management/commands/__init__.py`
- Create: `qna-service/classes/management/commands/import_official_timetable.py`
- Test: `qna-service/classes/tests/test_import.py`

**Interfaces:**
- Consumes: `classes.models.ClassOffering` (Task 2)
- Produces: 관리 명령 `import_official_timetable <xlsx_path> --year <int> --semester <str>`. 표준출력에 `"생성 N건, 갱신 M건"`을 남긴다.

- [ ] **Step 1: 실패하는 테스트 작성**

`qna-service/classes/tests/test_import.py`:

```python
from io import StringIO
from pathlib import Path

import pytest
from django.core.management import call_command

from classes.models import ClassOffering

# qna-service/classes/tests/test_import.py → parents[2] = qna-service → .parent = 레포 루트
SEED_XLSX = (
    Path(__file__).resolve().parents[2].parent
    / "arnav-server-starter" / "data" / "seed"
    / "2026-2강의시간표(한국어)_20260730.xlsx"
)

EXPECTED_ROWS = 2529
EXPECTED_DEPTS = 95


def run_import():
    out = StringIO()
    call_command(
        "import_official_timetable", str(SEED_XLSX),
        "--year", "2026", "--semester", "2학기", stdout=out,
    )
    return out.getvalue()


def test_seed_file_exists():
    assert SEED_XLSX.exists(), f"시드 엑셀을 찾을 수 없다: {SEED_XLSX}"


@pytest.mark.django_db
def test_import_loads_every_row():
    run_import()

    assert ClassOffering.objects.count() == EXPECTED_ROWS
    assert ClassOffering.objects.values("dept").distinct().count() == EXPECTED_DEPTS


@pytest.mark.django_db
def test_import_is_idempotent():
    """두 번 돌려도 중복이 쌓이지 않는다."""
    run_import()
    run_import()

    assert ClassOffering.objects.count() == EXPECTED_ROWS


@pytest.mark.django_db
def test_import_updates_changed_fields():
    """같은 5필드 키의 행은 갱신된다."""
    run_import()
    target = ClassOffering.objects.get(
        year=2026, semester="2학기", course_code="011839",
        section="001", dept="인문사회계열",
    )
    target.professor = "바뀐이름"
    target.save()

    run_import()

    target.refresh_from_db()
    assert target.professor == "김효숙"


@pytest.mark.django_db
def test_import_reads_professor_column_with_newline_in_header():
    """교수 컬럼 헤더는 "메인\\n교수명" — 줄바꿈이 들어있어 리터럴 매칭이 안 된다."""
    run_import()

    sample = ClassOffering.objects.get(
        year=2026, semester="2학기", course_code="011839",
        section="001", dept="인문사회계열",
    )
    assert sample.professor == "김효숙"
    assert sample.schedule == "화 18:00~19:00"
    assert sample.room == "집408"
```

- [ ] **Step 2: 테스트가 실패하는지 확인**

Run: `cd qna-service && python -m pytest classes/tests/test_import.py -v`
Expected: FAIL — `CommandError: Unknown command: 'import_official_timetable'`
(단 `test_seed_file_exists`는 PASS해야 한다. 실패한다면 경로가 틀린 것이니 먼저 고친다.)

- [ ] **Step 3: 관리 명령 구현**

`qna-service/classes/management/__init__.py`, `classes/management/commands/__init__.py`: 빈 파일.

`qna-service/classes/management/commands/import_official_timetable.py`:

```python
"""공식 강의시간표 엑셀을 ClassOffering으로 적재한다.

사용법:
    python manage.py import_official_timetable \\
        ../arnav-server-starter/data/seed/2026-2강의시간표\\(한국어\\)_20260730.xlsx \\
        --year 2026 --semester 2학기

전체 95개 학과를 적재한다 (courses.json처럼 건물로 필터링하지 않는다 — 이 기능은
건물·위치와 무관하다). 5필드 키로 update_or_create 하므로 여러 번 실행해도 안전하다.
"""
import openpyxl
from django.core.management.base import BaseCommand, CommandError

from classes.models import ClassOffering

# 헤더 실측값이 "메인\n교수명"이라 줄바꿈 때문에 리터럴 매칭이 안 된다.
PROFESSOR_HEADER_HINT = "교수"

COL_COURSE_CODE = "학수번호"
COL_SECTION = "분반"
COL_DEPT = "개설학과전공"
COL_NAME = "교과목명"
COL_SCHEDULE = "요일 및 강의시간"
COL_ROOM = "강의실"


class Command(BaseCommand):
    help = "공식 강의시간표 엑셀을 카탈로그로 적재한다 (멱등)."

    def add_arguments(self, parser):
        parser.add_argument("xlsx_path", help="강의시간표 xlsx 경로")
        parser.add_argument("--year", type=int, required=True)
        parser.add_argument("--semester", required=True, choices=["1학기", "2학기"])

    def handle(self, *args, **options):
        year = options["year"]
        semester = options["semester"]

        workbook = openpyxl.load_workbook(options["xlsx_path"], read_only=True, data_only=True)
        sheet = workbook[workbook.sheetnames[0]]
        rows = sheet.iter_rows(values_only=True)

        header = [str(cell) if cell is not None else "" for cell in next(rows)]
        index = {name: position for position, name in enumerate(header)}
        for required in (COL_COURSE_CODE, COL_SECTION, COL_DEPT, COL_NAME):
            if required not in index:
                raise CommandError(f"엑셀에 '{required}' 컬럼이 없다. 헤더: {header}")
        try:
            professor_at = next(i for i, name in enumerate(header) if PROFESSOR_HEADER_HINT in name)
        except StopIteration:
            raise CommandError(f"'{PROFESSOR_HEADER_HINT}'가 들어간 컬럼이 없다. 헤더: {header}")

        created_count = 0
        updated_count = 0
        for row in rows:
            if not any(row):
                continue
            _, created = ClassOffering.objects.update_or_create(
                year=year,
                semester=semester,
                course_code=row[index[COL_COURSE_CODE]],
                section=row[index[COL_SECTION]],
                dept=row[index[COL_DEPT]],
                defaults={
                    "name": row[index[COL_NAME]],
                    "professor": row[professor_at] or "",
                    "schedule": row[index[COL_SCHEDULE]] or "" if COL_SCHEDULE in index else "",
                    "room": row[index[COL_ROOM]] or "" if COL_ROOM in index else "",
                },
            )
            if created:
                created_count += 1
            else:
                updated_count += 1

        self.stdout.write(f"생성 {created_count}건, 갱신 {updated_count}건")
```

- [ ] **Step 4: 테스트가 통과하는지 확인**

Run: `cd qna-service && python -m pytest classes/tests/test_import.py -v`
Expected: 5 passed. 2,529행 적재를 세 테스트가 각각 수행하므로 30초 안팎 걸릴 수 있다.

- [ ] **Step 5: 실제 DB에 적재해보기**

Run:
```bash
cd qna-service
python manage.py migrate
python manage.py import_official_timetable "../arnav-server-starter/data/seed/2026-2강의시간표(한국어)_20260730.xlsx" --year 2026 --semester 2학기
```
Expected: `생성 2529건, 갱신 0건`

한 번 더 실행하면: `생성 0건, 갱신 2529건`

- [ ] **Step 6: 커밋**

```bash
git add qna-service
git commit -m "feat(qna) : 공식 강의시간표 엑셀 임포트 명령

2,529행 / 95개 학과를 5필드 키로 update_or_create 한다.
교수 컬럼 헤더에 줄바꿈이 있어 부분 문자열로 찾는다.

Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

## Task 4: 인증 API

학번으로 가입·로그인·로그아웃한다. 세션 인증이라 토큰 코드가 없다.

**Files:**
- Create: `qna-service/accounts/serializers.py`, `accounts/views.py`, `accounts/urls.py`
- Modify: `qna-service/config/urls.py` (`/api/auth/` 라우팅 추가)
- Test: `qna-service/accounts/tests/test_auth_api.py`

**Interfaces:**
- Consumes: `accounts.models.User` (Task 1)
- Produces:
  - `POST /api/auth/signup` — 요청 `{student_id, password, name}` → 201 `{student_id, name}`
  - `POST /api/auth/login` — 요청 `{student_id, password}` → 200 `{student_id, name}`
  - `POST /api/auth/logout` — 204
  - `accounts.serializers.SignupSerializer`

- [ ] **Step 1: 실패하는 테스트 작성**

`qna-service/accounts/tests/test_auth_api.py`:

```python
import pytest
from rest_framework.test import APIClient


@pytest.fixture
def client():
    return APIClient()


@pytest.mark.django_db
def test_signup_creates_account(client):
    response = client.post("/api/auth/signup", {
        "student_id": "20211234", "password": "pw1234", "name": "서현정",
    }, format="json")

    assert response.status_code == 201
    assert response.json() == {"student_id": "20211234", "name": "서현정"}


@pytest.mark.django_db
def test_signup_rejects_duplicate_student_id(client, user):
    response = client.post("/api/auth/signup", {
        "student_id": "20211234", "password": "other", "name": "다른사람",
    }, format="json")

    assert response.status_code == 400
    assert "이미 가입된 학번입니다." in str(response.json())


@pytest.mark.django_db
def test_login_then_logout(client, user):
    login = client.post("/api/auth/login", {
        "student_id": "20211234", "password": "pw1234",
    }, format="json")
    assert login.status_code == 200
    assert login.json()["name"] == "서현정"

    logout = client.post("/api/auth/logout")
    assert logout.status_code == 204


@pytest.mark.django_db
def test_login_rejects_wrong_password(client, user):
    response = client.post("/api/auth/login", {
        "student_id": "20211234", "password": "틀린비번",
    }, format="json")

    assert response.status_code == 400
```

- [ ] **Step 2: 테스트가 실패하는지 확인**

Run: `cd qna-service && python -m pytest accounts/tests/test_auth_api.py -v`
Expected: FAIL — 404 (라우팅 없음)

- [ ] **Step 3: 시리얼라이저 구현**

`qna-service/accounts/serializers.py`:

```python
from django.contrib.auth import authenticate, get_user_model
from rest_framework import serializers

User = get_user_model()


class SignupSerializer(serializers.Serializer):
    student_id = serializers.CharField(max_length=20)
    password = serializers.CharField(write_only=True, min_length=4)
    name = serializers.CharField(max_length=30)

    def validate_student_id(self, value):
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError("이미 가입된 학번입니다.")
        return value

    def create(self, validated_data):
        return User.objects.create_user(
            username=validated_data["student_id"],
            password=validated_data["password"],
            name=validated_data["name"],
        )


class LoginSerializer(serializers.Serializer):
    student_id = serializers.CharField(max_length=20)
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        user = authenticate(username=attrs["student_id"], password=attrs["password"])
        if user is None:
            raise serializers.ValidationError("학번 또는 비밀번호가 올바르지 않습니다.")
        attrs["user"] = user
        return attrs
```

- [ ] **Step 4: 뷰와 라우팅 구현**

`qna-service/accounts/views.py`:

```python
from django.contrib.auth import login, logout
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import LoginSerializer, SignupSerializer


def _account_payload(user):
    return {"student_id": user.username, "name": user.name}


class SignupView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = SignupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(_account_payload(user), status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        login(request, user)
        return Response(_account_payload(user))


class LogoutView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)
```

`qna-service/accounts/urls.py`:

```python
from django.urls import path

from .views import LoginView, LogoutView, SignupView

urlpatterns = [
    path("signup", SignupView.as_view()),
    path("login", LoginView.as_view()),
    path("logout", LogoutView.as_view()),
]
```

`qna-service/config/urls.py` 전체를 다음으로 교체:

```python
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
]
```

- [ ] **Step 5: 테스트가 통과하는지 확인**

Run: `cd qna-service && python -m pytest accounts -v`
Expected: 7 passed (Task 1의 3개 + 이번 4개)

- [ ] **Step 6: 커밋**

```bash
git add qna-service
git commit -m "feat(qna) : 학번 기반 가입·로그인·로그아웃 API

단일 오리진 배포라 세션 인증을 그대로 쓴다. 토큰 코드 없음.

Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

## Task 5: 수강등록과 수업 검색 API

카탈로그에서 내 수업을 찾아 등록하고, 잘못 골랐으면 취소한다.

**Files:**
- Modify: `qna-service/classes/models.py` (`Enrollment` 추가)
- Create: `qna-service/classes/serializers.py`, `classes/urls.py`
- Modify: `qna-service/classes/views.py` (신규 생성)
- Modify: `qna-service/config/urls.py` (`/api/classes/` 라우팅 추가)
- Modify: `qna-service/conftest.py` (`enrollment`, `auth_client` 픽스처 추가)
- Test: `qna-service/classes/tests/test_enrollment_api.py`

**Interfaces:**
- Consumes: `ClassOffering` (Task 2), `User` (Task 1), `settings.CURRENT_SEMESTER` (Task 1)
- Produces:
  - `classes.models.Enrollment` — `user`, `class_offering`, `created_at`. `unique_together = ("user", "class_offering")`
  - `GET /api/classes/search?q=` → 200 `[{id, year, semester, course_code, section, dept, name, professor, schedule, room}]`
  - `GET /api/classes/mine` → 200 같은 형태의 배열
  - `POST /api/classes/{id}/enroll` → 201 / 중복이면 400
  - `DELETE /api/classes/{id}/enroll` → 204 / 등록이 없으면 404
  - `classes.serializers.ClassOfferingSerializer`
  - conftest 픽스처: `auth_client(user)` → 로그인된 `APIClient`, `enrollment(user, offering)`

- [ ] **Step 1: 실패하는 테스트 작성**

`qna-service/conftest.py` 끝에 추가:

```python
@pytest.fixture
def auth_client(user):
    from rest_framework.test import APIClient

    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def enrollment(user, offering):
    from classes.models import Enrollment

    return Enrollment.objects.create(user=user, class_offering=offering)
```

`qna-service/classes/tests/test_enrollment_api.py`:

```python
import pytest
from rest_framework.test import APIClient

from classes.models import ClassOffering, Enrollment


@pytest.mark.django_db
def test_search_by_course_name(auth_client, offering):
    response = auth_client.get("/api/classes/search", {"q": "전공탐색"})

    assert response.status_code == 200
    assert [row["id"] for row in response.json()] == [offering.id]


@pytest.mark.django_db
def test_search_by_course_code(auth_client, offering):
    response = auth_client.get("/api/classes/search", {"q": "011839"})

    assert [row["id"] for row in response.json()] == [offering.id]


@pytest.mark.django_db
def test_search_excludes_other_semesters(auth_client, offering):
    """CURRENT_SEMESTER(2026, 2학기)가 아닌 강좌는 검색에 안 나온다."""
    ClassOffering.objects.create(
        year=2025, semester="2학기", course_code="011839", section="001",
        dept="컴퓨터공학과", name="세종인을위한전공탐색",
    )

    response = auth_client.get("/api/classes/search", {"q": "전공탐색"})

    assert [row["id"] for row in response.json()] == [offering.id]


@pytest.mark.django_db
def test_search_with_no_match_returns_empty(auth_client, offering):
    response = auth_client.get("/api/classes/search", {"q": "없는과목"})

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.django_db
def test_search_requires_login(offering):
    response = APIClient().get("/api/classes/search", {"q": "전공탐색"})

    assert response.status_code in (401, 403)


@pytest.mark.django_db
def test_enroll_then_appears_in_mine(auth_client, user, offering):
    enroll = auth_client.post(f"/api/classes/{offering.id}/enroll")
    assert enroll.status_code == 201

    mine = auth_client.get("/api/classes/mine")
    assert [row["id"] for row in mine.json()] == [offering.id]


@pytest.mark.django_db
def test_enrolling_twice_is_rejected(auth_client, offering, enrollment):
    response = auth_client.post(f"/api/classes/{offering.id}/enroll")

    assert response.status_code == 400


@pytest.mark.django_db
def test_unenroll_removes_from_mine(auth_client, offering, enrollment):
    response = auth_client.delete(f"/api/classes/{offering.id}/enroll")
    assert response.status_code == 204

    assert Enrollment.objects.count() == 0
    assert auth_client.get("/api/classes/mine").json() == []


@pytest.mark.django_db
def test_unenroll_without_enrollment_is_404(auth_client, offering):
    response = auth_client.delete(f"/api/classes/{offering.id}/enroll")

    assert response.status_code == 404
```

- [ ] **Step 2: 테스트가 실패하는지 확인**

Run: `cd qna-service && python -m pytest classes/tests/test_enrollment_api.py -v`
Expected: FAIL — `ImportError: cannot import name 'Enrollment'`

- [ ] **Step 3: Enrollment 모델 추가**

`qna-service/classes/models.py` 끝에 추가:

```python
class Enrollment(models.Model):
    """어떤 학생이 어떤 강좌를 듣는지."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="enrollments")
    class_offering = models.ForeignKey(ClassOffering, on_delete=models.CASCADE,
                                       related_name="enrollments")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "수강등록"
        constraints = [
            models.UniqueConstraint(fields=["user", "class_offering"], name="uniq_enrollment")
        ]

    def __str__(self):
        return f"{self.user.username} → {self.class_offering}"
```

- [ ] **Step 4: 마이그레이션 생성**

Run: `cd qna-service && python manage.py makemigrations classes`
Expected: `classes/migrations/0002_enrollment.py` 생성

- [ ] **Step 5: 시리얼라이저와 뷰 구현**

`qna-service/classes/serializers.py`:

```python
from rest_framework import serializers

from .models import ClassOffering


class ClassOfferingSerializer(serializers.ModelSerializer):
    class Meta:
        model = ClassOffering
        fields = ["id", "year", "semester", "course_code", "section", "dept",
                  "name", "professor", "schedule", "room"]
```

`qna-service/classes/views.py`:

```python
from django.conf import settings
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import ClassOffering, Enrollment
from .serializers import ClassOfferingSerializer


def current_semester_queryset():
    year, semester = settings.CURRENT_SEMESTER
    return ClassOffering.objects.filter(year=year, semester=semester)


class ClassSearchView(APIView):
    """과목명 또는 학수번호로 현재 학기 카탈로그를 찾는다."""

    def get(self, request):
        query = (request.query_params.get("q") or "").strip()
        if not query:
            return Response([])
        found = current_semester_queryset().filter(
            Q(name__icontains=query) | Q(course_code__startswith=query)
        ).order_by("name", "section")[:50]
        return Response(ClassOfferingSerializer(found, many=True).data)


class MyClassesView(APIView):
    def get(self, request):
        year, semester = settings.CURRENT_SEMESTER
        mine = ClassOffering.objects.filter(
            enrollments__user=request.user, year=year, semester=semester,
        ).order_by("name")
        return Response(ClassOfferingSerializer(mine, many=True).data)


class EnrollView(APIView):
    def post(self, request, class_id):
        offering = get_object_or_404(ClassOffering, id=class_id)
        _, created = Enrollment.objects.get_or_create(
            user=request.user, class_offering=offering
        )
        if not created:
            return Response({"detail": "이미 등록한 수업입니다."},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(ClassOfferingSerializer(offering).data,
                        status=status.HTTP_201_CREATED)

    def delete(self, request, class_id):
        enrollment = get_object_or_404(
            Enrollment, user=request.user, class_offering_id=class_id
        )
        enrollment.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
```

`qna-service/classes/urls.py`:

```python
from django.urls import path

from .views import ClassSearchView, EnrollView, MyClassesView

urlpatterns = [
    path("search", ClassSearchView.as_view()),
    path("mine", MyClassesView.as_view()),
    path("<int:class_id>/enroll", EnrollView.as_view()),
]
```

`qna-service/config/urls.py`의 `urlpatterns`에 한 줄 추가:

```python
    path("api/auth/", include("accounts.urls")),
    path("api/classes/", include("classes.urls")),
```

- [ ] **Step 6: 테스트가 통과하는지 확인**

Run: `cd qna-service && python -m pytest classes/tests/test_enrollment_api.py -v`
Expected: 9 passed

- [ ] **Step 7: 전체 테스트 확인**

Run: `cd qna-service && python -m pytest -v`
Expected: 전부 통과 (Task 1~5 누적)

- [ ] **Step 8: 커밋**

```bash
git add qna-service
git commit -m "feat(qna) : 수업 검색·수강등록·취소 API

검색은 CURRENT_SEMESTER 설정값으로만 학기를 거른다.

Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

## Task 6: AI 답변 서비스

LLM 호출을 한 파일에 격리한다. **키가 없거나 호출이 실패하면 `None`을 반환한다** — 예외를 밖으로 던지지 않는다. 호출부는 `None`이면 `Answer`를 만들지 않는다.

**Files:**
- Create: `qna-service/qna/__init__.py`, `qna/apps.py`, `qna/services/__init__.py`, `qna/services/answer.py`
- Create: `qna-service/qna/migrations/__init__.py`
- Modify: `qna-service/config/settings.py` (INSTALLED_APPS에 `"qna"` 추가)
- Test: `qna-service/qna/tests/__init__.py`, `qna/tests/test_answer_service.py`

**Interfaces:**
- Consumes: `ClassOffering` (Task 2)
- Produces:
  - `qna.services.answer.build_prompt(class_offering, question_text, week) -> str`
  - `qna.services.answer.generate_answer(class_offering, question_text, week) -> str | None`

- [ ] **Step 1: 실패하는 테스트 작성**

`qna-service/qna/tests/__init__.py`: 빈 파일.

`qna-service/qna/tests/test_answer_service.py`:

```python
import pytest

from qna.services import answer as answer_service


@pytest.mark.django_db
def test_prompt_carries_class_context(offering):
    prompt = answer_service.build_prompt(offering, "중간고사 범위가 어디까지인가요?", 7)

    assert "세종인을위한전공탐색" in prompt
    assert "김효숙" in prompt
    assert "컴퓨터공학과" in prompt
    assert "7주차" in prompt
    assert "중간고사 범위가 어디까지인가요?" in prompt
    assert "모른다" in prompt   # 추측 금지 지시가 들어있어야 한다


@pytest.mark.django_db
def test_returns_none_without_api_key(offering, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    assert answer_service.generate_answer(offering, "질문", 3) is None


@pytest.mark.django_db
def test_returns_none_when_llm_call_raises(offering, monkeypatch):
    """LLM이 죽어도 예외를 밖으로 던지지 않는다. 질문 저장 경로가 살아야 한다."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    def explode(*args, **kwargs):
        raise RuntimeError("네트워크 실패")

    monkeypatch.setattr(answer_service, "_call_model", explode)

    assert answer_service.generate_answer(offering, "질문", 3) is None


@pytest.mark.django_db
def test_returns_stripped_text_on_success(offering, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(answer_service, "_call_model", lambda prompt: "  답변입니다.  ")

    assert answer_service.generate_answer(offering, "질문", 3) == "답변입니다."


@pytest.mark.django_db
def test_blank_model_output_becomes_none(offering, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(answer_service, "_call_model", lambda prompt: "   ")

    assert answer_service.generate_answer(offering, "질문", 3) is None
```

- [ ] **Step 2: 테스트가 실패하는지 확인**

Run: `cd qna-service && python -m pytest qna -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'qna'`

- [ ] **Step 3: 서비스 구현**

`qna-service/qna/__init__.py`, `qna/migrations/__init__.py`, `qna/services/__init__.py`: 빈 파일.

`qna-service/qna/apps.py`:

```python
from django.apps import AppConfig


class QnaConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "qna"
```

`qna-service/qna/services/answer.py`:

```python
"""AI 답변 생성 — 이 파일이 LLM과 닿는 유일한 지점이다.

기존 nlu.py의 function calling 방식은 쓰지 않는다. 인텐트 목록이 정해진 위치
안내와 달리 자유 질의응답이라, 수업 컨텍스트를 프롬프트에 넣고 모델이 직접
답하게 한다.

룰 기반 폴백은 만들지 않는다. 자유 질의응답은 정규식·사전 매칭으로 대체할
방법이 없고, 억지 폴백은 틀린 답을 그럴듯하게 내놓아 오히려 해롭다. 키가
없거나 호출이 실패하면 None을 돌려주고, 호출부가 Answer를 만들지 않는다.
"""
import logging
import os

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-3.1-flash-lite"


def build_prompt(class_offering, question_text, week):
    return (
        f"'{class_offering.name}' 수업({class_offering.professor} 교수, "
        f"{class_offering.dept} 개설, {week}주차)을 듣는 학생의 질문에 답하세요. "
        f"확실하지 않으면 모른다고 답하고 추측하지 마세요.\n\n"
        f"질문: {question_text}"
    )


def _call_model(prompt):
    """실제 LLM 호출. 테스트는 이 함수를 monkeypatch로 갈아끼운다."""
    from google import genai

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    response = client.models.generate_content(
        model=os.environ.get("QNA_MODEL", DEFAULT_MODEL),
        contents=prompt,
    )
    return response.text or ""


def generate_answer(class_offering, question_text, week):
    """답변 문자열 또는 None. 예외를 밖으로 던지지 않는다."""
    if not os.environ.get("GEMINI_API_KEY"):
        logger.info("GEMINI_API_KEY가 없어 답변을 생성하지 않는다.")
        return None
    try:
        text = _call_model(build_prompt(class_offering, question_text, week))
    except Exception:
        logger.exception("답변 생성 실패 — 질문만 저장한다.")
        return None
    return text.strip() or None
```

- [ ] **Step 4: INSTALLED_APPS에 등록**

`qna-service/config/settings.py`의 `INSTALLED_APPS`에서 `"classes",` 다음 줄에 추가:

```python
    "classes",
    "qna",
```

- [ ] **Step 5: 테스트가 통과하는지 확인**

Run: `cd qna-service && python -m pytest qna -v`
Expected: 5 passed

- [ ] **Step 6: 커밋**

```bash
git add qna-service
git commit -m "feat(qna) : AI 답변 서비스 — 실패해도 None만 돌려준다

LLM 접점을 answer.py 한 파일로 격리한다. 룰 기반 폴백은 만들지 않는다.

Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

## Task 7: 질문·답변 모델과 API

이 프로젝트의 핵심이다. **미수강자 차단(403)**과 **AI 실패에도 질문 저장**이 여기서 보장된다.

**Files:**
- Create: `qna-service/qna/models.py`, `qna/serializers.py`, `qna/permissions.py`, `qna/views.py`, `qna/urls.py`, `qna/admin.py`
- Modify: `qna-service/config/urls.py` (`/api/classes/`에 질문 경로 추가)
- Test: `qna-service/qna/tests/test_question_api.py`

**Interfaces:**
- Consumes: `ClassOffering`·`Enrollment` (Task 2·5), `generate_answer` (Task 6), `auth_client`·`enrollment` 픽스처 (Task 5)
- Produces:
  - `qna.models.Question` — `class_offering`, `author`, `week:int`, `content:str`, `created_at`
  - `qna.models.Answer` — `question`(OneToOne), `content:str`, `created_at`
  - `qna.permissions.IsEnrolled`
  - `GET /api/classes/{id}/questions` → 200 페이지네이션 객체 `{count, next, previous, results:[...]}`
  - `POST /api/classes/{id}/questions` — 요청 `{content, week}` → 201 `{id, week, content, author_name, created_at, answer}`. `answer`는 문자열 또는 `null`
  - `GET /api/questions/{id}` → 200 같은 형태

- [ ] **Step 1: 실패하는 테스트 작성**

`qna-service/qna/tests/test_question_api.py`:

```python
import pytest

from qna.models import Question
from qna.services import answer as answer_service


@pytest.mark.django_db
def test_posting_question_without_enrollment_is_forbidden(auth_client, offering):
    response = auth_client.post(f"/api/classes/{offering.id}/questions", {
        "content": "중간고사 범위가 어디까지인가요?", "week": 7,
    }, format="json")

    assert response.status_code == 403


@pytest.mark.django_db
def test_listing_questions_without_enrollment_is_forbidden(auth_client, offering):
    response = auth_client.get(f"/api/classes/{offering.id}/questions")

    assert response.status_code == 403


@pytest.mark.django_db
def test_question_is_saved_even_without_api_key(auth_client, offering, enrollment, monkeypatch):
    """AI가 죽어도 게시판은 살아있어야 한다."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    response = auth_client.post(f"/api/classes/{offering.id}/questions", {
        "content": "중간고사 범위가 어디까지인가요?", "week": 7,
    }, format="json")

    assert response.status_code == 201
    assert response.json()["answer"] is None
    assert Question.objects.count() == 1


@pytest.mark.django_db
def test_question_gets_answer_when_model_responds(
    auth_client, offering, enrollment, monkeypatch
):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(answer_service, "_call_model", lambda prompt: "1~7주차입니다.")

    response = auth_client.post(f"/api/classes/{offering.id}/questions", {
        "content": "중간고사 범위가 어디까지인가요?", "week": 7,
    }, format="json")

    assert response.status_code == 201
    assert response.json()["answer"] == "1~7주차입니다."


@pytest.mark.django_db
@pytest.mark.parametrize("bad_week", [0, 17, -1])
def test_week_outside_1_to_16_is_rejected(auth_client, offering, enrollment, bad_week):
    response = auth_client.post(f"/api/classes/{offering.id}/questions", {
        "content": "질문", "week": bad_week,
    }, format="json")

    assert response.status_code == 400


@pytest.mark.django_db
def test_questions_are_listed_newest_first(auth_client, offering, enrollment, user):
    older = Question.objects.create(
        class_offering=offering, author=user, week=1, content="먼저 쓴 질문"
    )
    newer = Question.objects.create(
        class_offering=offering, author=user, week=2, content="나중에 쓴 질문"
    )

    response = auth_client.get(f"/api/classes/{offering.id}/questions")

    assert response.status_code == 200
    assert [row["id"] for row in response.json()["results"]] == [newer.id, older.id]


@pytest.mark.django_db
def test_question_detail_includes_author_name(auth_client, offering, enrollment, user):
    question = Question.objects.create(
        class_offering=offering, author=user, week=3, content="질문 내용"
    )

    response = auth_client.get(f"/api/questions/{question.id}")

    assert response.status_code == 200
    assert response.json()["author_name"] == "서현정"
    assert response.json()["week"] == 3
```

- [ ] **Step 2: 테스트가 실패하는지 확인**

Run: `cd qna-service && python -m pytest qna/tests/test_question_api.py -v`
Expected: FAIL — `ImportError: cannot import name 'Question' from 'qna.models'`

- [ ] **Step 3: 모델 구현**

`qna-service/qna/models.py`:

```python
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

MIN_WEEK = 1
MAX_WEEK = 16


class Question(models.Model):
    """수업 하나에 달린 질문.

    week를 함께 기록하는 이유: 학기가 달라 날짜가 안 맞아도 주차가 같으면
    진도가 비슷하다. 지난 학기 질문을 주차로 맞춰 비교할 수 있게 한다.
    """

    class_offering = models.ForeignKey("classes.ClassOffering", on_delete=models.CASCADE,
                                       related_name="questions")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                               related_name="questions")
    week = models.PositiveSmallIntegerField(
        "주차", validators=[MinValueValidator(MIN_WEEK), MaxValueValidator(MAX_WEEK)]
    )
    content = models.TextField("질문 내용")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "질문"
        # 같은 요청 안에서 연달아 만들면 created_at이 같을 수 있어 id를 보조 키로 둔다.
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["class_offering", "-created_at"]),
            models.Index(fields=["class_offering", "week"]),
        ]

    def __str__(self):
        return f"[{self.week}주차] {self.content[:30]}"


class Answer(models.Model):
    """질문당 AI 답변 1개. 생성에 실패하면 아예 만들지 않는다."""

    question = models.OneToOneField(Question, on_delete=models.CASCADE,
                                    related_name="answer")
    content = models.TextField("답변 내용")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "답변"

    def __str__(self):
        return self.content[:30]
```

`qna-service/qna/admin.py`:

```python
from django.contrib import admin

from .models import Answer, Question

admin.site.register(Question)
admin.site.register(Answer)
```

- [ ] **Step 4: 마이그레이션 생성**

Run: `cd qna-service && python manage.py makemigrations qna`
Expected: `qna/migrations/0001_initial.py` 생성. `Create model Question`, `Create model Answer`가 보인다.

- [ ] **Step 5: 권한 클래스와 시리얼라이저 구현**

`qna-service/qna/permissions.py`:

```python
from classes.models import ClassOffering, Enrollment
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import PermissionDenied


def require_enrollment(user, class_id):
    """해당 강좌를 듣는 사용자만 통과. 아니면 403."""
    offering = get_object_or_404(ClassOffering, id=class_id)
    if not Enrollment.objects.filter(user=user, class_offering=offering).exists():
        raise PermissionDenied("수강 중인 수업만 볼 수 있습니다.")
    return offering


def require_lineage_enrollment(user, class_id):
    """같은 계보(학수번호+학과)의 아무 학기에든 등록돼 있으면 통과.

    지금 학기에 듣고 있으면 지난 학기를 직접 수강하지 않았어도 그 질문을
    참고할 수 있게 한다는 설계 의도를 그대로 구현한 것이다.
    """
    offering = get_object_or_404(ClassOffering, id=class_id)
    in_lineage = Enrollment.objects.filter(
        user=user,
        class_offering__course_code=offering.course_code,
        class_offering__dept=offering.dept,
    ).exists()
    if not in_lineage:
        raise PermissionDenied("같은 과목을 수강한 적이 있어야 볼 수 있습니다.")
    return offering
```

`qna-service/qna/serializers.py`:

```python
from rest_framework import serializers

from .models import MAX_WEEK, MIN_WEEK, Question


class QuestionSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.name", read_only=True)
    answer = serializers.SerializerMethodField()

    class Meta:
        model = Question
        fields = ["id", "week", "content", "author_name", "created_at", "answer"]

    def get_answer(self, obj):
        """답변이 없으면 null. 프론트는 이때 "답변 준비 중"을 보여준다."""
        answer = getattr(obj, "answer", None)
        return answer.content if answer else None


class QuestionCreateSerializer(serializers.Serializer):
    content = serializers.CharField()
    week = serializers.IntegerField(min_value=MIN_WEEK, max_value=MAX_WEEK)
```

- [ ] **Step 6: 뷰와 라우팅 구현**

`qna-service/qna/views.py`:

```python
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Answer, Question
from .permissions import require_enrollment
from .serializers import QuestionCreateSerializer, QuestionSerializer
from .services.answer import generate_answer


class ClassQuestionsView(APIView):
    """수강 중인 수업의 질문 목록과 작성."""

    def get(self, request, class_id):
        offering = require_enrollment(request.user, class_id)
        questions = (Question.objects
                     .filter(class_offering=offering)
                     .select_related("author", "answer"))
        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(questions, request)
        return paginator.get_paginated_response(
            QuestionSerializer(page, many=True).data
        )

    def post(self, request, class_id):
        offering = require_enrollment(request.user, class_id)
        form = QuestionCreateSerializer(data=request.data)
        form.is_valid(raise_exception=True)

        question = Question.objects.create(
            class_offering=offering,
            author=request.user,
            week=form.validated_data["week"],
            content=form.validated_data["content"],
        )

        # 답변 생성이 실패해도 질문은 이미 저장됐다. Answer만 안 생긴다.
        text = generate_answer(offering, question.content, question.week)
        if text:
            Answer.objects.create(question=question, content=text)

        question.refresh_from_db()
        return Response(QuestionSerializer(question).data,
                        status=status.HTTP_201_CREATED)


class QuestionDetailView(APIView):
    def get(self, request, question_id):
        question = get_object_or_404(
            Question.objects.select_related("author", "answer", "class_offering"),
            id=question_id,
        )
        require_enrollment(request.user, question.class_offering_id)
        return Response(QuestionSerializer(question).data)
```

`qna-service/qna/urls.py`:

```python
from django.urls import path

from .views import ClassQuestionsView, QuestionDetailView

class_urlpatterns = [
    path("<int:class_id>/questions", ClassQuestionsView.as_view()),
]

question_urlpatterns = [
    path("<int:question_id>", QuestionDetailView.as_view()),
]
```

`qna-service/config/urls.py` 전체를 다음으로 교체:

```python
from django.contrib import admin
from django.urls import include, path

from qna.urls import class_urlpatterns as qna_class_urls
from qna.urls import question_urlpatterns

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/classes/", include("classes.urls")),
    path("api/classes/", include((qna_class_urls, "qna-classes"))),
    path("api/questions/", include((question_urlpatterns, "qna-questions"))),
]
```

- [ ] **Step 7: 테스트가 통과하는지 확인**

Run: `cd qna-service && python -m pytest qna/tests/test_question_api.py -v`
Expected: 9 passed (parametrize 3개 포함)

- [ ] **Step 8: 전체 테스트 확인**

Run: `cd qna-service && python -m pytest -v`
Expected: 전부 통과

- [ ] **Step 9: 커밋**

```bash
git add qna-service
git commit -m "feat(qna) : 질문·답변 모델과 수업별 Q&A API

미수강자는 403으로 막고, AI 답변이 실패해도 질문은 저장된다.

Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

## Task 8: 지난 학기 열람 API

같은 과목의 다른 학기 질문을 주차로 맞춰 읽는다. 읽기 전용이다.

**Files:**
- Modify: `qna-service/classes/views.py` (`RelatedOfferingsView` 추가)
- Modify: `qna-service/classes/urls.py`
- Modify: `qna-service/qna/views.py` (`RelatedQuestionsView` 추가)
- Modify: `qna-service/qna/urls.py`
- Test: `qna-service/qna/tests/test_lineage_api.py`

**Interfaces:**
- Consumes: `ClassOffering.related_offerings()` (Task 2), `require_lineage_enrollment` (Task 7), `QuestionSerializer` (Task 7)
- Produces:
  - `GET /api/classes/{id}/related-offerings` → 200 `[{id, year, semester, ...}]` (최신 학기 순)
  - `GET /api/classes/{id}/related-questions?week=` → 200 페이지네이션 객체. `week` 생략 시 전체

- [ ] **Step 1: 실패하는 테스트 작성**

`qna-service/qna/tests/test_lineage_api.py`:

```python
import pytest

from classes.models import ClassOffering
from qna.models import Question


@pytest.fixture
def last_year_offering(db, offering):
    """같은 과목의 작년 개설분 (학수번호·학과 동일, 연도·분반·교수 다름)."""
    return ClassOffering.objects.create(
        year=2025, semester="2학기", course_code=offering.course_code,
        section="003", dept=offering.dept, name=offering.name,
        professor="지난학기교수",
    )


@pytest.fixture
def last_year_questions(db, last_year_offering, other_user):
    return {
        3: Question.objects.create(class_offering=last_year_offering, author=other_user,
                                   week=3, content="3주차 질문"),
        7: Question.objects.create(class_offering=last_year_offering, author=other_user,
                                   week=7, content="7주차 질문"),
    }


@pytest.mark.django_db
def test_related_offerings_lists_other_semesters(auth_client, offering, enrollment,
                                                 last_year_offering):
    response = auth_client.get(f"/api/classes/{offering.id}/related-offerings")

    assert response.status_code == 200
    assert [row["id"] for row in response.json()] == [last_year_offering.id]


@pytest.mark.django_db
def test_related_questions_returns_past_semester_questions(
    auth_client, offering, enrollment, last_year_offering, last_year_questions
):
    """지난 학기를 직접 수강하지 않았어도, 지금 그 과목을 들으면 읽을 수 있다."""
    response = auth_client.get(f"/api/classes/{last_year_offering.id}/related-questions")

    assert response.status_code == 200
    assert response.json()["count"] == 2


@pytest.mark.django_db
def test_related_questions_filters_by_week(
    auth_client, offering, enrollment, last_year_offering, last_year_questions
):
    response = auth_client.get(
        f"/api/classes/{last_year_offering.id}/related-questions", {"week": 3}
    )

    results = response.json()["results"]
    assert [row["id"] for row in results] == [last_year_questions[3].id]


@pytest.mark.django_db
def test_related_questions_denied_without_lineage_enrollment(
    auth_client, last_year_offering, last_year_questions
):
    """계보 어느 학기에도 등록이 없으면 못 본다."""
    response = auth_client.get(f"/api/classes/{last_year_offering.id}/related-questions")

    assert response.status_code == 403


@pytest.mark.django_db
def test_related_questions_ignores_other_dept_with_same_course_code(
    auth_client, offering, enrollment, other_user
):
    """학수번호가 같아도 학과가 다르면 다른 과목이다."""
    other_dept = ClassOffering.objects.create(
        year=2025, semester="2학기", course_code=offering.course_code,
        section="001", dept="건축학과", name=offering.name,
    )
    Question.objects.create(class_offering=other_dept, author=other_user,
                            week=3, content="건축과 질문")

    response = auth_client.get(f"/api/classes/{other_dept.id}/related-questions")

    assert response.status_code == 403
```

- [ ] **Step 2: 테스트가 실패하는지 확인**

Run: `cd qna-service && python -m pytest qna/tests/test_lineage_api.py -v`
Expected: FAIL — 404 (라우팅 없음)

- [ ] **Step 3: 계보 목록 뷰 구현**

`qna-service/classes/views.py` 끝에 추가:

```python
class RelatedOfferingsView(APIView):
    """같은 과목(학수번호+학과)의 다른 학기 목록."""

    def get(self, request, class_id):
        offering = get_object_or_404(ClassOffering, id=class_id)
        return Response(
            ClassOfferingSerializer(offering.related_offerings(), many=True).data
        )
```

`qna-service/classes/urls.py`의 import와 `urlpatterns`를 다음으로 교체:

```python
from django.urls import path

from .views import ClassSearchView, EnrollView, MyClassesView, RelatedOfferingsView

urlpatterns = [
    path("search", ClassSearchView.as_view()),
    path("mine", MyClassesView.as_view()),
    path("<int:class_id>/enroll", EnrollView.as_view()),
    path("<int:class_id>/related-offerings", RelatedOfferingsView.as_view()),
]
```

- [ ] **Step 4: 지난 학기 질문 뷰 구현**

`qna-service/qna/views.py`의 import 줄을 다음으로 교체:

```python
from .permissions import require_enrollment, require_lineage_enrollment
```

같은 파일 끝에 추가:

```python
class RelatedQuestionsView(APIView):
    """같은 계보의 지난 학기 질문. 읽기 전용, week로 거를 수 있다."""

    def get(self, request, class_id):
        offering = require_lineage_enrollment(request.user, class_id)
        questions = (Question.objects
                     .filter(class_offering=offering)
                     .select_related("author", "answer"))

        week = request.query_params.get("week")
        if week:
            questions = questions.filter(week=week)

        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(questions, request)
        return paginator.get_paginated_response(
            QuestionSerializer(page, many=True).data
        )
```

`qna-service/qna/urls.py`를 다음으로 교체:

```python
from django.urls import path

from .views import ClassQuestionsView, QuestionDetailView, RelatedQuestionsView

class_urlpatterns = [
    path("<int:class_id>/questions", ClassQuestionsView.as_view()),
    path("<int:class_id>/related-questions", RelatedQuestionsView.as_view()),
]

question_urlpatterns = [
    path("<int:question_id>", QuestionDetailView.as_view()),
]
```

- [ ] **Step 5: 테스트가 통과하는지 확인**

Run: `cd qna-service && python -m pytest qna/tests/test_lineage_api.py -v`
Expected: 5 passed

- [ ] **Step 6: 전체 테스트 확인**

Run: `cd qna-service && python -m pytest -v`
Expected: 전부 통과 (Task 1~8 누적, 약 40개)

- [ ] **Step 7: 커밋**

```bash
git add qna-service
git commit -m "feat(qna) : 지난 학기 질문 열람 API (계보 + 주차 필터)

같은 계보의 아무 학기에든 등록돼 있으면 읽을 수 있다.

Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

## Task 9: 현재 주차 계산 API

설계 문서 §6.3의 "주차 기본값은 개강일로부터 경과 주를 계산해 채운다"를 구현한다. 프론트가 질문 작성 폼의 주차 드롭다운 초기값으로 쓴다.

주차 상한·하한 상수를 `classes`로 옮기고 `qna`가 그것을 읽게 한다. 반대 방향(`classes → qna`)이면 앱 의존이 순환한다.

**Files:**
- Create: `qna-service/classes/services/__init__.py`, `classes/services/semester.py`
- Modify: `qna-service/classes/views.py` (`CurrentSemesterView` 추가)
- Modify: `qna-service/classes/urls.py` (`semester_urlpatterns` 추가)
- Modify: `qna-service/config/urls.py` (`/api/semester/` 라우팅 추가)
- Modify: `qna-service/qna/models.py` (`MIN_WEEK`/`MAX_WEEK` 정의를 import로 교체)
- Test: `qna-service/classes/tests/test_semester.py`

**Interfaces:**
- Consumes: `settings.CURRENT_SEMESTER`·`settings.SEMESTER_START` (Task 1)
- Produces:
  - `classes.services.semester.MIN_WEEK = 1`, `MAX_WEEK = 16`
  - `classes.services.semester.current_week(today: date | None = None) -> int` — 1~16으로 잘라서 반환
  - `GET /api/semester/current` → 200 `{"year": 2026, "semester": "2학기", "week": 3}`
  - `qna.models`는 `MIN_WEEK`/`MAX_WEEK`를 여기서 import해 그대로 재노출한다 (`qna/serializers.py`의 `from .models import MAX_WEEK, MIN_WEEK`는 수정 없이 계속 동작한다)

- [ ] **Step 1: 실패하는 테스트 작성**

`qna-service/classes/tests/test_semester.py`:

```python
from datetime import date

import pytest

from classes.services.semester import MAX_WEEK, MIN_WEEK, current_week


def test_first_day_of_semester_is_week_1():
    assert current_week(today=date(2026, 9, 1)) == 1


def test_six_days_in_is_still_week_1():
    assert current_week(today=date(2026, 9, 7)) == 1


def test_two_weeks_in_is_week_3():
    assert current_week(today=date(2026, 9, 15)) == 3


def test_before_semester_starts_clamps_to_first_week():
    assert current_week(today=date(2026, 8, 1)) == MIN_WEEK


def test_long_after_semester_clamps_to_last_week():
    assert current_week(today=date(2027, 3, 1)) == MAX_WEEK


def test_unknown_semester_falls_back_to_first_week(settings):
    settings.SEMESTER_START = {}

    assert current_week(today=date(2026, 9, 15)) == MIN_WEEK


@pytest.mark.django_db
def test_current_semester_endpoint(auth_client):
    response = auth_client.get("/api/semester/current")

    assert response.status_code == 200
    body = response.json()
    assert body["year"] == 2026
    assert body["semester"] == "2학기"
    assert MIN_WEEK <= body["week"] <= MAX_WEEK
```

- [ ] **Step 2: 테스트가 실패하는지 확인**

Run: `cd qna-service && python -m pytest classes/tests/test_semester.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'classes.services'`

- [ ] **Step 3: 주차 계산 구현**

`qna-service/classes/services/__init__.py`: 빈 파일.

`qna-service/classes/services/semester.py`:

```python
"""학기 주차 계산.

주차 상한·하한을 여기(classes)에 두고 qna가 읽어간다. 앱 의존은
qna → classes 한 방향으로만 흐르므로 반대로 두면 순환한다.
"""
from datetime import date

from django.conf import settings

MIN_WEEK = 1
MAX_WEEK = 16


def current_week(today=None):
    """CURRENT_SEMESTER의 개강일로부터 오늘이 몇 주차인지. 1~16으로 자른다.

    자동 계산은 어디까지나 입력 폼의 초기값이다. 휴강·보강으로 실제 진도와
    어긋날 수 있으므로 학생이 고칠 수 있어야 한다.
    """
    start = settings.SEMESTER_START.get(settings.CURRENT_SEMESTER)
    if start is None:
        return MIN_WEEK
    if today is None:
        today = date.today()
    week = (today - start).days // 7 + 1
    return max(MIN_WEEK, min(MAX_WEEK, week))
```

- [ ] **Step 4: 뷰와 라우팅 추가**

`qna-service/classes/views.py` 끝에 추가:

```python
class CurrentSemesterView(APIView):
    """프론트가 질문 폼의 주차 초기값을 채울 때 쓴다."""

    def get(self, request):
        year, semester = settings.CURRENT_SEMESTER
        return Response({"year": year, "semester": semester, "week": current_week()})
```

같은 파일 상단 import에 한 줄 추가:

```python
from .services.semester import current_week
```

`qna-service/classes/urls.py`를 다음으로 교체:

```python
from django.urls import path

from .views import (ClassSearchView, CurrentSemesterView, EnrollView,
                    MyClassesView, RelatedOfferingsView)

urlpatterns = [
    path("search", ClassSearchView.as_view()),
    path("mine", MyClassesView.as_view()),
    path("<int:class_id>/enroll", EnrollView.as_view()),
    path("<int:class_id>/related-offerings", RelatedOfferingsView.as_view()),
]

semester_urlpatterns = [
    path("current", CurrentSemesterView.as_view()),
]
```

`qna-service/config/urls.py`를 다음으로 교체:

```python
from django.contrib import admin
from django.urls import include, path

from classes.urls import semester_urlpatterns
from qna.urls import class_urlpatterns as qna_class_urls
from qna.urls import question_urlpatterns

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/classes/", include("classes.urls")),
    path("api/classes/", include((qna_class_urls, "qna-classes"))),
    path("api/questions/", include((question_urlpatterns, "qna-questions"))),
    path("api/semester/", include((semester_urlpatterns, "semester"))),
]
```

- [ ] **Step 5: qna가 상수를 classes에서 읽게 바꾸기**

`qna-service/qna/models.py`의 상단 import와 상수 정의를 다음으로 교체:

```python
from classes.services.semester import MAX_WEEK, MIN_WEEK
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
```

즉 기존의 다음 두 줄을 **삭제**한다:

```python
MIN_WEEK = 1
MAX_WEEK = 16
```

`qna/serializers.py`의 `from .models import MAX_WEEK, MIN_WEEK, Question`은 그대로 둔다 — import된 이름도 `qna.models`의 속성이므로 계속 동작한다.

- [ ] **Step 6: 테스트가 통과하는지 확인**

Run: `cd qna-service && python -m pytest classes/tests/test_semester.py -v`
Expected: 7 passed

- [ ] **Step 7: 전체 테스트 확인**

Run: `cd qna-service && python -m pytest -v`
Expected: 전부 통과. 특히 Task 7의 `test_week_outside_1_to_16_is_rejected`가 여전히 통과해야 한다 (상수 위치만 옮겼고 값은 그대로다).

- [ ] **Step 8: 커밋**

```bash
git add qna-service
git commit -m "feat(qna) : 개강일 기준 현재 주차 계산 API

주차 상한·하한을 classes로 옮겨 qna가 읽는다. 앱 의존은 한 방향만 유지.

Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>"
```

---

## 완료 기준

이 계획이 끝나면 다음이 성립한다.

- [ ] `cd qna-service && python -m pytest`가 전부 통과한다
- [ ] `python manage.py import_official_timetable ... --year 2026 --semester 2학기`가 `생성 2529건`을 출력하고, 두 번째 실행에서 `갱신 2529건`을 출력한다
- [ ] `arnav-server-starter/` 아래 파일이 하나도 변경되지 않았다 (`git status`로 확인)
- [ ] 설계 문서 §5의 API 12개가 전부 존재한다 (인증 3 + 수업 4 + 질문 3 + 계보 2), 여기에 `GET /api/semester/current`가 더해진다
- [ ] 설계 문서 §10의 테스트 6가지가 모두 존재한다:
  1. 임포트 2,529건 → `test_import_loads_every_row`
  2. 멱등 → `test_import_is_idempotent`
  3. 5필드 유일성 → `test_same_five_field_key_is_rejected`
  4. 미수강자 403 → `test_listing_questions_without_enrollment_is_forbidden`
  5. 키 없어도 저장 → `test_question_is_saved_even_without_api_key`
  6. 주차 필터 → `test_related_questions_filters_by_week`

## 다음 계획으로 넘길 것

- React 프론트엔드 4개 화면 (설계 문서 §8)
- Dockerfile 멀티스테이지 + WhiteNoise 정적 서빙
- Railway 서비스 ② 생성, Postgres 연결, Watch Paths
- **CSRF 처리** — DRF `SessionAuthentication`은 POST에 CSRF 토큰을 요구한다. 테스트의 `APIClient`는 이를 검사하지 않으므로 이 계획에서는 드러나지 않는다. 프론트엔드에서 `X-CSRFToken` 헤더를 보내야 한다
- 설계 문서 §13의 열린 질문 3개 (`dockerfilePath` 하위 경로, 서비스 ① Watch Paths, 2026-2학기 실제 개강일)

### 최종 리뷰 인계 (2026-08-09, 구현 완료 시점 기록)

구현이 끝나고 전체 브랜치 리뷰 + 픽스 웨이브(61 passed)까지 마친 상태에서, 다음 계획이 알아야 할 것들.

**프론트 계약**
- 목록 응답이 두 형태다: `search`/`mine`/`related-offerings`는 **bare array**, `questions`/`related-questions`는 **페이지네이션 객체** `{count,next,previous,results}`. 설계 §5는 questions에만 페이지네이션을 요구했고 구현이 그대로다 — 프론트가 설계 문서만 보고 짜면 걸린다
- CSRF: 로그인 응답이 `csrftoken` 쿠키를 굽는다. 이후 모든 인증 POST에 쿠키 값을 `X-CSRFToken` 헤더로 보낼 것. `test_csrf_flow_like_a_real_browser`(accounts)가 이 계약을 증명한다
- URL에 trailing slash 없음 — `/api/classes/mine/`은 404다. 프론트 fetch 경로를 정확히 맞출 것
- 질문 `content`는 2000자 제한(400). 주차는 1~16 밖이면 400

**배포 시 주의**
- Railway Root Directory를 `qna-service`로 잡으면 **시드 엑셀이 빌드 컨텍스트에서 빠진다** — 루트 컨텍스트 + `dockerfilePath` (안 되면 루트 `Dockerfile.qna`)
- `CSRF_TRUSTED_ORIGINS` 환경변수는 콤마 뒤 공백 없이 (현재 파싱이 strip을 안 한다)
- `SECURE_PROXY_SSL_HEADER`가 무조건 설정돼 있다 — Railway처럼 프록시가 헤더를 소유하는 환경 전제. 다른 배포 경로를 쓰게 되면 재검토
- Railway에서 `DJANGO_SECRET_KEY` 누락 시 부팅이 ImproperlyConfigured로 죽는다 (의도된 동작 — 조용한 폴백 방지)
- 배포 직후 **실 Gemini 스모크 테스트 1회** 필수: 키 오류·모델명 오타·리전 제한은 전부 "답변 준비 중"으로만 보여서 무키 상태와 구분이 안 된다

**수용한 한계 (설계 §12에 반영됨)**
- 수강등록은 자기신고제. 등록 가능 대상을 현재 학기로 제한해 과거 학기 열람 우회만 막았다
- 질문 상세(`/api/questions/{id}`)의 거부 경로는 형제 엔드포인트 테스트로만 간접 증명된다 (같은 게이트 함수 공유)
