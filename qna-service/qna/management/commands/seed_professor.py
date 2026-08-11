"""시연용 교수 계정을 만든다 - `manage.py seed_professor --class-id 1`.

## 왜 시드인가

학술제 시연에서는 실제 세종대 교수 계정을 쓸 수 없다. 그 계정이 sejong-univ-auth를
통과하는지 확인할 방법이 없고(진짜 교번과 비밀번호가 필요하다), 검증하지 못한 인증
경로를 시연에 세우지 않는다는 판단은 이 레포에서 이미 내렸다.

## 확인 흔적을 남기지 않는다

`sejong_verified_at`을 비워 둔다. 학교가 확인해 준 계정이 아니라는 사실이 데이터에
그대로 남아야, 나중에 진짜 교수님을 들일 때 시드 계정을 골라낼 수 있다. 여기에
가짜 확인 시각을 찍으면 그 구별이 영구히 사라진다.

## 이 계정이 문을 여는 이유

교수 판정은 계정 플래그가 아니라 **시간표의 메인교수명 대조**다
(classes/services/teaching.py). 그래서 이름·학과를 그 강좌에 맞춰 넣는 것만으로
문이 열린다 - 특별한 권한을 주는 코드가 따로 없다. 시연 계정과 실제 교수 계정이
같은 문을 지나간다는 뜻이기도 하다.

**화면에 내보내는 글에는 em-dash(U+2014)를 쓰지 않는다** (cp949에 없어서 죽는다).
"""
from classes.models import ClassOffering
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

DEFAULT_USERNAME = "P0001"
DEFAULT_PASSWORD = "demo1234"


class Command(BaseCommand):
    help = "한 강좌의 메인교수명에 맞춘 시연용 교수 계정을 만든다."

    def add_arguments(self, parser):
        parser.add_argument("--class-id", type=int, required=True)
        parser.add_argument("--username", default=DEFAULT_USERNAME,
                            help=f"로그인 아이디 (기본 {DEFAULT_USERNAME})")
        parser.add_argument("--password", default=DEFAULT_PASSWORD)

    def handle(self, *args, **options):
        try:
            offering = ClassOffering.objects.get(id=options["class_id"])
        except ClassOffering.DoesNotExist:
            raise CommandError(f"{options['class_id']}번 강좌가 없습니다.")

        name = (offering.professor or "").strip()
        if not name:
            # 대조할 것이 없는 강좌다. 만들어도 리포트가 열리지 않는다.
            raise CommandError(f"{offering}에 메인교수명이 없어 계정을 만들 수 없습니다.")

        User = get_user_model()
        username = options["username"]
        account, created = User.objects.get_or_create(
            username=username,
            defaults={"name": name, "major": (offering.dept or "").strip()},
        )
        # 이미 있으면 이름·학과를 지금 강좌에 맞춘다. 시연 대상을 바꿀 때
        # 계정을 지웠다 만들지 않아도 되게 한다.
        account.name = name
        account.major = (offering.dept or "").strip()
        account.set_password(options["password"])
        account.save()

        self.stdout.write(
            f"{'만들었습니다' if created else '갱신했습니다'}: {username} / "
            f"{options['password']} · {name} · {account.major}"
        )
        self.stdout.write(f"리포트 주소: /class/{offering.id}/report")
