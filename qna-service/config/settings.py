import os
from datetime import date
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

from config.settings_helpers import trusted_csrf_origins

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key")
# Railway에서 DJANGO_SECRET_KEY를 빠뜨리면 조용히 레포 공개 키로 뜨는 사고를 막는다.
if os.environ.get("RAILWAY_ENVIRONMENT_NAME") and SECRET_KEY == "dev-only-insecure-key":
    raise ImproperlyConfigured("DJANGO_SECRET_KEY 환경변수를 설정해야 한다.")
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
    "classes",
    "qna",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "frontend" / "dist"],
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
        conn_health_checks=True,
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
    # SessionAuthentication은 WWW-Authenticate 헤더가 없어 DRF가 인증 실패를
    # 403으로 내려준다. 그 상태코드만 401로 정정해, 진짜 권한 거부
    # (PermissionDenied, 예: 수강 미등록)의 403과 구분되게 한다.
    # 자세한 이유는 config/exception_handler.py 참고.
    "EXCEPTION_HANDLER": "config.exception_handler.custom_exception_handler",
}

# "현재 학기"는 이 값 하나로만 정의한다. 날짜로 추론하지 않는다.
CURRENT_SEMESTER = (2026, "2학기")
# 세종대 공식 학사일정(sejong.ac.kr 학사일정, 09.01 "2학기 개강") 확인값.
# 주차 계산의 기준점이므로 학기가 바뀌면 반드시 학사일정을 다시 확인하고 추가한다.
SEMESTER_START = {(2026, "2학기"): date(2026, 9, 1)}

LANGUAGE_CODE = "ko-kr"
TIME_ZONE = "Asia/Seoul"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
# Vite 빌드 산출물. 로컬에서 빌드한 적 없으면 폴더가 없다 — 그때는 빈 목록.
STATICFILES_DIRS = [d for d in [BASE_DIR / "frontend" / "dist"] if d.exists()]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    # Vite가 이미 파일명에 콘텐츠 해시를 박으므로 Manifest 스토리지는 불필요 —
    # gzip/brotli 압축본만 만들어 서빙한다.
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Railway 등 TLS 종료 프록시 뒤에서는 Origin 검증이 http로 계산돼 모든 POST가 403이 된다.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# DEBUG가 아니라 실제 Railway 배포 여부로 게이트 — 그래야 로컬/테스트에서 DJANGO_DEBUG를 안 켜도
# (예: CI가 기본값 False로 pytest를 돌려도) http 테스트 요청이 https로 리다이렉트되지 않는다.
SECURE_SSL_REDIRECT = bool(os.environ.get("RAILWAY_ENVIRONMENT_NAME"))
CSRF_TRUSTED_ORIGINS = trusted_csrf_origins(os.environ.get("CSRF_TRUSTED_ORIGINS", ""), DEBUG)
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
# 프론트와 백엔드가 같은 오리진이다(Django가 Vite 빌드를 직접 서빙 — Dockerfile.qna).
# 그래서 CORS도, SameSite=None 크로스사이트 쿠키도 필요 없다. 기본값 Lax가 CSRF 방어에
# 더 안전하고, 서드파티 쿠키를 막는 브라우저(사파리 기본, 파이어폭스)에서도 로그인이 살아 있다.
# 프론트를 별도 도메인으로 분리하게 되면 그때 CORS와 SameSite=None을 함께 들여와야 한다.
