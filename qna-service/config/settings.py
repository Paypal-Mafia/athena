import os
from datetime import date
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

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
    "corsheaders",
    "rest_framework",
    "accounts",
    "classes",
    "qna",
]

MIDDLEWARE = [
    # CORS 미들웨어는 응답을 만들어낼 수 있는 다른 미들웨어(Common/WhiteNoise)보다 앞에 있어야
    # 그 응답에도 CORS 헤더가 붙는다.
    "corsheaders.middleware.CorsMiddleware",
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
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Railway 등 TLS 종료 프록시 뒤에서는 Origin 검증이 http로 계산돼 모든 POST가 403이 된다.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# DEBUG가 아니라 실제 Railway 배포 여부로 게이트 — 그래야 로컬/테스트에서 DJANGO_DEBUG를 안 켜도
# (예: CI가 기본값 False로 pytest를 돌려도) http 테스트 요청이 https로 리다이렉트되지 않는다.
SECURE_SSL_REDIRECT = bool(os.environ.get("RAILWAY_ENVIRONMENT_NAME"))
CSRF_TRUSTED_ORIGINS = [o for o in os.environ.get("CSRF_TRUSTED_ORIGINS", "").split(",") if o]
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG

# --- CORS (프론트: Vercel / 백엔드: Railway — 서로 다른 오리진) -----------------------------
# 세션 쿠키 기반 인증(SessionAuthentication)이라 와일드카드 오리진을 못 쓴다: 브라우저가
# Access-Control-Allow-Origin: * 와 credentials(쿠키 전송)를 같이 허용하지 않기 때문에,
# 반드시 Vercel 도메인을 명시적으로 CORS_ALLOWED_ORIGINS에 넣어야 한다.
CORS_ALLOWED_ORIGINS = [o for o in os.environ.get("CORS_ALLOWED_ORIGINS", "").split(",") if o]
CORS_ALLOW_CREDENTIALS = True

# 로그인 세션 쿠키·CSRF 쿠키를 크로스 사이트(vercel.app -> railway.app)로 보내려면 SameSite=None
# 이 필요하다 (SameSite=None은 Secure 쿠키에서만 허용되므로 DEBUG=False일 때만 적용).
SESSION_COOKIE_SAMESITE = "None" if not DEBUG else "Lax"
CSRF_COOKIE_SAMESITE = "None" if not DEBUG else "Lax"
