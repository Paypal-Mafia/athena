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
