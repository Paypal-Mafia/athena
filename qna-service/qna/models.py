from classes.services.semester import MAX_WEEK, MIN_WEEK
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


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
