"""`manage.py seed_professor` — 시연용 교수 계정.

학술제 시연에서는 실제 세종대 교수 계정을 쓸 수 없다. 그 계정이 sejong-univ-auth를
통과하는지 확인할 방법이 없고(진짜 교번과 비밀번호가 필요하다), 검증하지 못한 인증
경로를 시연에 세우지 않는다는 판단은 이 레포에서 이미 한 번 내렸다.

그래서 이름·학과를 시간표에 맞춰 넣은 계정을 만든다. **확인 흔적은 남기지 않는다** —
`sejong_verified_at`이 비어 있으면 "학교가 확인해 준 계정이 아니다"가 데이터에 그대로
남아, 나중에 진짜 교수님을 들일 때 시드 계정을 골라낼 수 있다.

가장 중요한 시험은 마지막 것이다: **이 시드가 실제로 그 문을 여는가.** 시드와 문이
서로 다른 규칙을 쓰면 시연 당일 로그인은 되는데 리포트가 403이 된다.
"""
import pytest
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from qna.permissions import require_teaching


def test_the_account_matches_the_listed_professor(offering):
    call_command("seed_professor", class_id=offering.id)

    account = get_user_model().objects.get(username="P0001")
    assert account.name == offering.professor
    assert account.major == offering.dept


def test_the_seeded_account_opens_the_report_door(offering):
    """시드와 문이 다른 규칙을 쓰면 시연 당일 리포트가 403이 된다."""
    call_command("seed_professor", class_id=offering.id)
    account = get_user_model().objects.get(username="P0001")

    assert require_teaching(account, offering.id) == offering


def test_it_leaves_no_sejong_verification_trace(offering):
    """학교가 확인해 준 계정이 아니다. 그 사실이 데이터에 남아야 한다."""
    call_command("seed_professor", class_id=offering.id)

    account = get_user_model().objects.get(username="P0001")
    assert account.sejong_verified_at is None
    assert account.sejong_verified_by == ""


def test_running_it_twice_does_not_pile_up_accounts(offering):
    call_command("seed_professor", class_id=offering.id)
    call_command("seed_professor", class_id=offering.id)

    assert get_user_model().objects.filter(username="P0001").count() == 1


def test_a_custom_username_can_be_given(offering):
    """한 시연에서 강좌가 둘이면 계정도 둘이어야 한다."""
    call_command("seed_professor", class_id=offering.id, username="P0002")

    assert get_user_model().objects.filter(username="P0002").exists()


def test_an_offering_without_a_listed_professor_is_an_error(offering):
    """메인교수명이 비어 있으면 대조할 것이 없다 - 열리지 않는 계정을 만들지 않는다."""
    offering.professor = ""
    offering.save(update_fields=["professor"])

    with pytest.raises(CommandError):
        call_command("seed_professor", class_id=offering.id)


def test_an_unknown_class_is_an_error(db):
    with pytest.raises(CommandError):
        call_command("seed_professor", class_id=999999)
