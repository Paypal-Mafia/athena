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


@pytest.fixture(autouse=True)
def _no_real_llm(monkeypatch):
    """개발자 .env의 GEMINI_API_KEY가 테스트로 새어들지 않게 한다.

    키가 필요한 테스트는 본문에서 setenv로 덮어쓴다 — autouse가 먼저 돌므로 안전.
    """
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
