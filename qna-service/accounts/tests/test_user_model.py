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
