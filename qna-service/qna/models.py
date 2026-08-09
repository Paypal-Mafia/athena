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


class ClassMaterial(models.Model):
    """한 사람이 올린 한 주차의 강의자료.

    자료는 수업이 아니라 **올린 사람**에게 매인다. 강의자료는 교수 저작물이라
    학생끼리 공유하면 저작권 침해다. 원본은 올린 사람만 보고, 이 자료를 근거로
    만들어진 질문·답변만 수업 단위로 공유된다.

    PDF 원본은 보관하되, 내려받을 수 있는 사람은 올린 본인으로 제한한다.
    텍스트만 추출해 보여주면 뷰어가 나쁜 OCR처럼 보여서, 원본도 함께 남기기로
    했다 — 다만 저작권 전제(원본 비공개)는 그대로 지킨다.

    원본은 파일시스템이 아니라 이 행의 BinaryField에 담는다. Railway 컨테이너의
    디스크는 배포마다 지워지므로 FileField로 저장하면 재배포 때 조용히
    사라진다. Railway Volume을 쓰면 우리가 손댈 수 없는 대시보드 설정이
    필요하다. 파일이 몇 MB 수준이라 이 규모에서는 BinaryField로 행에 같이
    담는 편이 맞다.
    """

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                              related_name="materials")
    class_offering = models.ForeignKey("classes.ClassOffering", on_delete=models.CASCADE,
                                       related_name="materials")
    week = models.PositiveSmallIntegerField(
        "주차", validators=[MinValueValidator(MIN_WEEK), MaxValueValidator(MAX_WEEK)]
    )
    filename = models.CharField("파일명", max_length=255)
    pages = models.JSONField("페이지별 텍스트", default=dict)
    # 기존 행 중 원본 없이 텍스트만 있는 행이 있어 null 허용 — 마이그레이션 이후에도
    # 유효해야 한다.
    original_pdf = models.BinaryField("PDF 원본", null=True, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "강의자료"
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "class_offering", "week"],
                name="uniq_material_per_owner_week",
            )
        ]

    def __str__(self):
        return f"[{self.week}주차] {self.filename}"

    @property
    def page_count(self):
        return len(self.pages)

    def page_text(self, number):
        """JSON 키는 문자열로 저장되므로 정수 페이지 번호를 문자열로 맞춰 찾는다."""
        return self.pages.get(str(number), "")

    def page_map(self):
        """{정수 페이지 번호: 텍스트}. 프롬프트 구성과 근거 검증이 정수 키를 쓴다."""
        return {int(number): text for number, text in self.pages.items()}

    @classmethod
    def material_for(cls, user, class_offering, week):
        """이 사람이 이 주차에 올린 자료. 없으면 None."""
        return cls.objects.filter(
            owner=user, class_offering=class_offering, week=week
        ).first()


class Answer(models.Model):
    """질문당 AI 답변 1개. 생성에 실패하면 아예 만들지 않는다.

    근거는 페이지 번호와 짧은 인용문만 남긴다. 이 둘은 질문·답변과 함께
    공유되지만, 그것을 자료 위에 칠하는 일은 자기 자료를 가진 사람만 할 수
    있다 — 원본을 공유하지 않는다는 설계가 여기서도 지켜진다.
    """

    question = models.OneToOneField(Question, on_delete=models.CASCADE,
                                    related_name="answer")
    content = models.TextField("답변 내용")
    evidence_page = models.PositiveSmallIntegerField("근거 페이지", null=True, blank=True)
    evidence_quote = models.TextField("근거 인용문", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "답변"

    def __str__(self):
        return self.content[:30]
