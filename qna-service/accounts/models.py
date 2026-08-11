from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """username에 학번이 들어간다.

    Django는 프로젝트 시작 후 User 모델 교체가 사실상 불가능하므로,
    지금 당장 추가 필드가 name 하나뿐이어도 AbstractUser를 상속해둔다.
    """

    name = models.CharField("이름", max_length=30)

    # 아래 셋은 세종대 확인의 흔적이다. 포털 비밀번호는 여기에도, 어디에도 없다 —
    # 가입 요청 메모리에서 한 번 쓰고 버린다(accounts/services/sejong_member.py).
    major = models.CharField("학과", max_length=60, blank=True)
    sejong_verified_at = models.DateTimeField("세종대 확인 시각", null=True, blank=True)
    sejong_verified_by = models.CharField("확인 방식", max_length=40, blank=True)

    @property
    def is_sejong_verified(self) -> bool:
        """확인 대신 시각을 저장하는 이유: 불리언은 '언제'를 잃어버린다.

        학교 사이트가 바뀌어 확인 로직을 갈아엎게 되면, 어느 시점 이전에 확인된
        계정을 다시 확인시킬지 정해야 한다. 그때 필요한 건 참/거짓이 아니라 날짜다.
        """
        return self.sejong_verified_at is not None

    def __str__(self):
        return f"{self.username} {self.name}"
